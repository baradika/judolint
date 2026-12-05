"""Same-origin, queue-based crawler with priority ordering and robots.txt."""

from __future__ import annotations

import heapq
from dataclasses import dataclass, field
from urllib.parse import urlsplit
from urllib.robotparser import RobotFileParser

from ..config import Settings
from ..keywords import DIRECT_TERMS, SLANG_TERMS
from .extractor import ExtractedContent, extract_content
from .obscura import ObscuraRenderer, ObscuraUnavailable
from .static import HostRateLimiter, StaticFetcher

RELEVANCE_TERMS = tuple(DIRECT_TERMS) + tuple(SLANG_TERMS)
RENDER_TEXT_THRESHOLD = 200


@dataclass
class CrawlPage:
    url: str
    final_url: str
    status: int | None
    content_type: str | None
    html: str
    extracted: ExtractedContent
    rendered: bool = False
    depth: int = 0
    redirect_chain: list[str] = field(default_factory=list)
    error: str | None = None
    skipped_reason: str | None = None


class RobotsCache:
    def __init__(self, fetcher: StaticFetcher) -> None:
        self.fetcher = fetcher
        self._cache: dict[str, RobotFileParser | None] = {}

    def _parser(self, url: str) -> RobotFileParser | None:
        parts = urlsplit(url)
        host = parts.hostname or ""
        if host in self._cache:
            return self._cache[host]
        robots_url = f"{parts.scheme}://{parts.netloc}/robots.txt"
        parser: RobotFileParser | None = None
        result = self.fetcher.fetch(robots_url, max_bytes=200_000)
        if result.status == 200 and result.html:
            parser = RobotFileParser()
            parser.parse(result.html.splitlines())
        self._cache[host] = parser
        return parser

    def allows(self, url: str) -> bool:
        parser = self._parser(url)
        if parser is None:
            return True
        return parser.can_fetch("*", url)


def _crawl_key(url: str) -> str:
    parts = urlsplit(url)
    host = (parts.hostname or "").lower()
    path = (parts.path or "/").rstrip("/") or "/"
    return f"{host}{path}"


def _relevance_score(url: str, anchor_text: str = "") -> int:
    haystack = f"{url} {anchor_text}".lower()
    return sum(1 for term in RELEVANCE_TERMS if term in haystack)


class Crawler:
    def __init__(
        self,
        settings: Settings,
        fetcher: StaticFetcher,
        renderer: ObscuraRenderer,
        limiter: HostRateLimiter,
        robots: RobotsCache,
    ) -> None:
        self.settings = settings
        self.fetcher = fetcher
        self.renderer = renderer
        self.limiter = limiter
        self.robots = robots

    def crawl(
        self,
        start_url: str,
        max_pages: int | None = None,
        max_depth: int | None = None,
        render: bool = True,
        should_stop=None,
    ) -> list[CrawlPage]:
        max_pages = max_pages or self.settings.max_pages_per_domain
        max_depth = self.settings.max_crawl_depth if max_depth is None else max_depth
        start_host = (urlsplit(start_url).hostname or "").lower()

        counter = 0
        # heap entries: (-score, counter, depth, url)
        queue: list[tuple[int, int, int, str]] = [(-100, counter, 0, start_url)]
        visited: set[str] = set()
        pages: list[CrawlPage] = []

        while queue and len(pages) < max_pages:
            if should_stop is not None and should_stop():
                break
            _, _, depth, url = heapq.heappop(queue)
            key = _crawl_key(url)
            if key in visited:
                continue
            visited.add(key)

            host = (urlsplit(url).hostname or "").lower()
            if host != start_host:
                continue

            if not self.robots.allows(url):
                pages.append(
                    CrawlPage(
                        url=url,
                        final_url=url,
                        status=None,
                        content_type=None,
                        html="",
                        extracted=extract_content("", url),
                        depth=depth,
                        skipped_reason="diblokir robots.txt",
                    )
                )
                continue

            page = self._fetch_and_extract(url, depth, render)
            pages.append(page)

            if depth >= max_depth:
                continue
            for link in page.extracted.internal_links:
                link_url = link["url"]
                link_host = (urlsplit(link_url).hostname or "").lower()
                if link_host != start_host or _crawl_key(link_url) in visited:
                    continue
                counter += 1
                score = _relevance_score(link_url, link.get("text", ""))
                heapq.heappush(queue, (-score, counter, depth + 1, link_url))

        return pages

    def _fetch_and_extract(self, url: str, depth: int, render: bool) -> CrawlPage:
        host = (urlsplit(url).hostname or "").lower()
        self.limiter.wait(host)
        result = self.fetcher.fetch(url)

        base = CrawlPage(
            url=url,
            final_url=result.final_url,
            status=result.status,
            content_type=result.content_type,
            html="",
            extracted=extract_content("", url),
            depth=depth,
            redirect_chain=result.redirect_chain,
        )
        if result.error:
            base.error = result.error
            return base
        if result.skipped_reason:
            base.skipped_reason = result.skipped_reason
            return base

        extracted = extract_content(result.html, result.final_url)
        rendered = False
        if render and len(extracted.text) < RENDER_TEXT_THRESHOLD and self.renderer.is_available():
            try:
                rendered_page = self.renderer.render(result.final_url)
                if rendered_page.html:
                    extracted = extract_content(rendered_page.html, rendered_page.final_url)
                    result.final_url = rendered_page.final_url
                    result.html = rendered_page.html
                    rendered = True
            except (ObscuraUnavailable, Exception):
                rendered = False

        base.final_url = result.final_url
        base.html = result.html
        base.extracted = extracted
        base.rendered = rendered
        return base
