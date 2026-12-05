"""Shared runtime services (providers, scraper, AI, allowance)."""

from __future__ import annotations

import httpx

from .config import Settings
from .discovery.searxng_provider import SearxNGProvider
from .discovery.service import DiscoveryService
from .discovery.subdomains import SubdomainEnumerator
from .discovery.tavily_provider import TavilyProvider
from .intelligence.deepseek import DeepSeekClient
from .intelligence.tokenharbor import AllowanceService
from .scraping.crawler import Crawler, RobotsCache
from .scraping.obscura import ObscuraRenderer
from .scraping.static import HostRateLimiter, StaticFetcher


class Services:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        self.http_client = httpx.Client(timeout=settings.request_timeout)

        self.tavily = TavilyProvider(settings, client=self.http_client)
        self.searxng = SearxNGProvider(settings, client=self.http_client)
        self.providers = {"tavily": self.tavily, "searxng": self.searxng}
        self.discovery = DiscoveryService(settings, self.providers)
        self.subdomains = SubdomainEnumerator(settings, client=self.http_client)

        self.fetcher = StaticFetcher(settings, client=self.http_client)
        self.renderer = ObscuraRenderer(settings)
        self.limiter = HostRateLimiter(settings.request_delay)
        self.robots = RobotsCache(self.fetcher)
        self.crawler = Crawler(settings, self.fetcher, self.renderer, self.limiter, self.robots)

        self.allowance = AllowanceService(settings)
        self.ai_client = DeepSeekClient(settings)

    def close(self) -> None:
        self.fetcher.close()
        self.allowance.close()
        self.ai_client.close()
        self.http_client.close()
