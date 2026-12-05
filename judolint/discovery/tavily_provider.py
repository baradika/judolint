"""Tavily Search API provider."""

from __future__ import annotations

import httpx

from ..config import Settings
from .base import SearchProviderError, SearchResult, request_with_retries

TAVILY_ENDPOINT = "https://api.tavily.com/search"


class TavilyProvider:
    name = "tavily"
    provider_type = "search_api"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self.api_key = settings.tavily_api_key
        self._owns_client = client is None
        self.client = client or httpx.Client(timeout=settings.request_timeout)

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def is_available(self) -> tuple[bool, str | None]:
        if not self.api_key:
            return False, "TAVILY_API_KEY belum diset"
        return True, None

    def search(self, query: str, max_results: int) -> list[SearchResult]:
        available, reason = self.is_available()
        if not available:
            raise SearchProviderError(reason or "Tavily tidak tersedia")

        payload = {
            "query": query,
            "search_depth": self.settings.tavily_search_depth,
            "max_results": max_results,
            "include_answer": False,
            "include_raw_content": False,
        }
        headers = {"Authorization": f"Bearer {self.api_key}"}
        response = request_with_retries(
            self.client,
            "POST",
            TAVILY_ENDPOINT,
            json=payload,
            headers=headers,
        )
        if response.status_code in (401, 403):
            raise SearchProviderError("kredensial Tavily ditolak")
        if response.status_code >= 400:
            raise SearchProviderError(f"Tavily mengembalikan {response.status_code}")

        data = response.json()
        results: list[SearchResult] = []
        for rank, item in enumerate(data.get("results", []), start=1):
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
