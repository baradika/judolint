"""Static HTTP fetcher with SSRF validation, size limits, and redirect checks."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from urllib.parse import urljoin

import httpx

from ..config import Settings
from ..url_safety import UnsafeTargetError, validate_target

ALLOWED_CONTENT_TYPES = (
    "text/html",
    "application/xhtml+xml",
    "text/plain",
    "application/xml",
    "text/xml",
)

DEFAULT_HEADERS = {
    "User-Agent": "JudolintBot/0.1 (+public-osint; contact=admin)",
    "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,text/plain;q=0.8",
    "Accept-Language": "id,en;q=0.7",
}


@dataclass
class FetchResult:
    url: str
    final_url: str
    status: int | None
    content_type: str | None
    html: str
    redirect_chain: list[str] = field(default_factory=list)
    encoding: str | None = None
    error: str | None = None
    skipped_reason: str | None = None


class HostRateLimiter:
    """Simple minimum-interval limiter keyed by host."""

    def __init__(self, min_interval: float) -> None:
        self.min_interval = min_interval
        self._last: dict[str, float] = {}
        self._lock = threading.Lock()

    def wait(self, host: str) -> None:
        with self._lock:
            now = time.monotonic()
            last = self._last.get(host)
            delay = 0.0
            if last is not None:
                delay = self.min_interval - (now - last)
            self._last[host] = now + max(delay, 0.0)
        if delay > 0:
            time.sleep(delay)


class StaticFetcher:
    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self._owns_client = client is None
        self.client = client or httpx.Client(
            timeout=settings.request_timeout,
            headers=DEFAULT_HEADERS,
            follow_redirects=False,
            verify=True,
        )

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def fetch(self, url: str, max_bytes: int | None = None) -> FetchResult:
        limit = max_bytes or self.settings.max_response_bytes
        current = url
        chain: list[str] = []
        try:
            for _ in range(self.settings.max_redirects + 1):
                validate_target(current, allow_private=self.settings.allow_private_network)
                with self.client.stream("GET", current) as response:
                    if response.status_code in (301, 302, 303, 307, 308):
                        location = response.headers.get("location")
                        if not location:
                            return self._error(url, current, chain, "redirect tanpa Location")
                        chain.append(current)
                        current = urljoin(current, location)
                        continue
                    return self._read_response(url, str(response.url), response, chain, limit)
            return self._error(url, current, chain, "melebihi batas redirect")
        except UnsafeTargetError as exc:
            return self._error(url, current, chain, f"target tidak aman: {exc}")
        except httpx.HTTPError as exc:
            return self._error(url, current, chain, f"kesalahan HTTP: {exc}")

    def _read_response(
        self, original: str, final_url: str, response: httpx.Response, chain: list[str], limit: int
    ) -> FetchResult:
        raw_content_type = response.headers.get("content-type", "")
        content_type = raw_content_type.split(";")[0].strip().lower()
        if content_type and not any(
            content_type.startswith(allowed) for allowed in ALLOWED_CONTENT_TYPES
        ):
            return FetchResult(
                url=original,
                final_url=final_url,
                status=response.status_code,
                content_type=content_type,
                html="",
                redirect_chain=chain,
                skipped_reason=f"tipe konten tidak didukung: {content_type}",
            )

        chunks: list[bytes] = []
        total = 0
        for chunk in response.iter_bytes():
            total += len(chunk)
            if total > limit:
                return FetchResult(
                    url=original,
                    final_url=final_url,
                    status=response.status_code,
                    content_type=content_type,
                    html="",
                    redirect_chain=chain,
                    skipped_reason=f"melebihi batas ukuran {limit} byte",
                )
            chunks.append(chunk)
        body = b"".join(chunks)

        encoding = response.charset_encoding or response.encoding or "utf-8"
        try:
            html = body.decode(encoding, errors="replace")
        except LookupError:
            html = body.decode("utf-8", errors="replace")

        return FetchResult(
            url=original,
            final_url=final_url,
            status=response.status_code,
            content_type=content_type,
            html=html,
            redirect_chain=chain,
            encoding=encoding,
        )

    @staticmethod
    def _error(url: str, current: str, chain: list[str], message: str) -> FetchResult:
        return FetchResult(
            url=url,
            final_url=current,
            status=None,
            content_type=None,
            html="",
            redirect_chain=chain,
            error=message,
        )
