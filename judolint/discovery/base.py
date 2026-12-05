"""Discovery provider interface and shared HTTP retry helper."""

from __future__ import annotations

import time
from dataclasses import dataclass
from typing import Protocol

import httpx


@dataclass
class SearchResult:
    provider: str
    query: str
    title: str
    url: str
    snippet: str
    score: float | None
    rank: int


class SearchProviderError(RuntimeError):
    def __init__(self, message: str, retryable: bool = False) -> None:
        super().__init__(message)
        self.retryable = retryable


class SearchProvider(Protocol):
    name: str
    provider_type: str

    def is_available(self) -> tuple[bool, str | None]: ...

    def search(self, query: str, max_results: int) -> list[SearchResult]: ...


def request_with_retries(
    client: httpx.Client,
    method: str,
    url: str,
    *,
    max_retries: int = 3,
    backoff_base: float = 1.0,
    **kwargs,
) -> httpx.Response:
    """Send a request, retrying timeouts, 5xx, and 429 with Retry-After support."""
    last_error: Exception | None = None
    for attempt in range(max_retries + 1):
        try:
            response = client.request(method, url, **kwargs)
        except httpx.HTTPError as exc:
            last_error = exc
            if attempt >= max_retries:
                break
            time.sleep(backoff_base * (2**attempt))
            continue

        if response.status_code == 429:
            retry_after = response.headers.get("Retry-After")
            if retry_after and retry_after.isdigit():
                delay = float(retry_after)
            else:
                delay = backoff_base * (2**attempt)
            if attempt >= max_retries:
                raise SearchProviderError(
                    f"rate limited (429) setelah {max_retries} percobaan", retryable=True
                )
            time.sleep(delay)
            continue

        if response.status_code >= 500:
            last_error = SearchProviderError(
                f"provider error {response.status_code}", retryable=True
            )
            if attempt >= max_retries:
                break
            time.sleep(backoff_base * (2**attempt))
            continue

        return response

    raise SearchProviderError(f"permintaan gagal: {last_error}", retryable=True)
