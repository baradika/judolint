"""Discovery orchestration across configured providers."""

from __future__ import annotations

import time
from dataclasses import dataclass, field

from ..config import Settings
from .base import SearchProvider, SearchProviderError, SearchResult

DISCOVERY_INTERVAL_SECONDS = 1.0


@dataclass
class DiscoveryOutcome:
    results: list[SearchResult] = field(default_factory=list)
    provider_errors: list[tuple[str, str]] = field(default_factory=list)
    queries_run: int = 0


def provider_usable(provider: SearchProvider) -> tuple[bool, str | None]:
    """Config availability plus an optional cheap reachability probe."""
    available, reason = provider.is_available()
    if not available:
        return False, reason
    probe = getattr(provider, "reachable", None)
    if callable(probe):
        try:
            if not probe():
                return False, f"tidak dapat dijangkau di {getattr(provider, 'base_url', '?')}"
        except Exception:  # noqa: BLE001 - a failed probe means the provider is unusable
            return False, "gagal memeriksa ketersediaan provider"
    return True, None


class DiscoveryService:
    def __init__(self, settings: Settings, providers: dict[str, SearchProvider]) -> None:
        self.settings = settings
        self.providers = providers

    def provider_status(self) -> list[tuple[str, str, bool, str | None]]:
        statuses = []
        for name, provider in self.providers.items():
            available, reason = provider_usable(provider)
            statuses.append((name, provider.provider_type, available, reason))
        return statuses

    def run(
        self,
        queries: list[str],
        provider_names: list[str],
        max_results: int,
        on_result=None,
        should_stop=None,
    ) -> DiscoveryOutcome:
        outcome = DiscoveryOutcome()
        selected = [
            self.providers[name]
            for name in provider_names
            if name in self.providers and provider_usable(self.providers[name])[0]
        ]
        if not selected:
            outcome.provider_errors.append(("all", "tidak ada provider yang tersedia"))
            return outcome

        for query in queries:
            if should_stop is not None and should_stop():
                break
            for provider in selected:
                if should_stop is not None and should_stop():
                    break
                try:
                    results = provider.search(query, max_results)
                except SearchProviderError as exc:
                    outcome.provider_errors.append((provider.name, str(exc)))
                    continue
                outcome.queries_run += 1
                for result in results:
                    outcome.results.append(result)
                    if on_result is not None:
                        on_result(result)
                time.sleep(DISCOVERY_INTERVAL_SECONDS)
        return outcome
