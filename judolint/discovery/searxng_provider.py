"""SearXNG provider for a user-controlled instance with JSON output."""

from __future__ import annotations

import httpx

from ..config import Settings
from .base import SearchProviderError, SearchResult, request_with_retries


class SearxNGProvider:
    name = "searxng"
    provider_type = "metasearch"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self.base_url = settings.searxng_base_url.rstrip("/")
        self._owns_client = client is None
        self.client = client or httpx.Client(timeout=settings.request_timeout)

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def is_available(self) -> tuple[bool, str | None]:
        if not self.base_url:
            return False, "SEARXNG_BASE_URL belum diset"
        return True, None

    def reachable(self, timeout: float = 2.0) -> bool:
        if not self.base_url:
            return False
        try:
            response = self.client.get(f"{self.base_url}/", timeout=timeout)
        except httpx.HTTPError:
            return False
        return response.status_code < 500

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        available, reason = self.is_available()
        if not available:
            raise SearchProviderError(reason or "SearXNG tidak tersedia")

        response = request_with_retries(
            self.client,
            "GET",
            f"{self.base_url}/search",
            params={"q": query, "format": "json", "safesearch": 0},
        )
        if response.status_code == 403:
            raise SearchProviderError(
                "SearXNG menolak permintaan JSON (format json mungkin tidak aktif)"
            )
        if response.status_code >= 400:
            raise SearchProviderError(f"SearXNG mengembalikan {response.status_code}")

        try:
            data = response.json()
        except ValueError as exc:
            raise SearchProviderError("respons SearXNG bukan JSON valid") from exc

        results: list[SearchResult] = []
        for rank, item in enumerate(data.get("results", [])[:max_results], start=1):
            url = item.get("url")
            if not url:
                continue
            score = item.get("score")
            results.append(
                SearchResult(
                    provider=self.name,
                    query=query,
                    title=item.get("title", "") or "",
                    url=url,
                    snippet=item.get("content", "") or "",
                    score=float(score) if isinstance(score, (int, float)) else None,
                    rank=rank,
                )
            )
        return results
