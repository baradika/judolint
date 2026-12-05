from judolint.config import Settings
from judolint.scraping.crawler import Crawler, RobotsCache
from judolint.scraping.obscura import RenderedPage
from judolint.scraping.static import FetchResult, HostRateLimiter


class FakeFetcher:
    def __init__(self, pages, robots=None):
        self.pages = pages
        self.robots = robots
        self.calls = []

    def fetch(self, url, max_bytes=None):
        self.calls.append(url)
        if url.endswith("/robots.txt"):
            return FetchResult(
                url=url,
                final_url=url,
                status=200 if self.robots else 404,
                content_type="text/plain",
                html=self.robots or "",
            )
        html = self.pages.get(url)
        if html is None:
            return FetchResult(
                url=url, final_url=url, status=404, content_type="text/html", html="", error="404"
            )
        return FetchResult(
            url=url, final_url=url, status=200, content_type="text/html", html=html
        )

    def close(self):
        pass


class FakeRenderer:
    def __init__(self, available=True, rendered_html=None, text=""):
        self.available = available
        self.rendered_html = rendered_html or (
            "<html><body><h1>Slot Gacor</h1><p>Deposit QRIS dan withdraw maksimal</p></body></html>"
        )
        self.text = text
        self.calls = []

    def is_available(self):
        return self.available

    def render(self, url, screenshot_path=None):
        self.calls.append(url)
        return RenderedPage(
            url=url,
            final_url=url,
            status=200,
            title="Rendered",
            html=self.rendered_html,
            text="Slot Gacor Deposit QRIS",
            screenshot_path=screenshot_path,
        )


def settings(**overrides):
    base = dict(
        database_url="sqlite:///:memory:",
        request_delay=0.0,
        max_pages_per_domain=5,
        max_crawl_depth=1,
        render_enabled=False,
        allow_private_network=True,
    )
    base.update(overrides)
    return Settings(**base)


def build(pages, renderer=None, robots=None, overrides=None):
    s = settings(**(overrides or {}))
    fetcher = FakeFetcher(pages, robots=robots)
    renderer = renderer or FakeRenderer(available=False)
    limiter = HostRateLimiter(0.0)
    robots_cache = RobotsCache(fetcher)
    return Crawler(s, fetcher, renderer, limiter, robots_cache), fetcher, renderer


LINK_PAGE = (
    "<html><body><p>Halaman utama {'x' * 0}</p>"
    "<a href='https://example.test/a'>internal</a>"
    "<a href='https://external.test/x'>external</a></body></html>"
)


def test_same_origin_only():
    pages = {
        "https://example.test/": LINK_PAGE,
        "https://example.test/a": "<html><body><p>halaman a yang cukup panjang untuk teks</p></body></html>",
        "https://external.test/x": "<html><body><p>external</p></body></html>",
    }
    crawler, fetcher, _ = build(pages)
    result = crawler.crawl("https://example.test/")
    crawled = {page.url for page in result}
    assert "https://example.test/" in crawled
    assert "https://example.test/a" in crawled
    assert "https://external.test/x" not in crawled
    assert "https://external.test/x" not in fetcher.calls


def test_max_pages_limit():
    pages = {"https://example.test/": LINK_PAGE}
    for i in range(10):
        pages[f"https://example.test/{i}"] = f"<html><body><p>page {i} content</p></body></html>"
        pages["https://example.test/"] = pages["https://example.test/"].replace(
            "</body>", f"<a href='/{i}'>l{i}</a></body>"
        )
    crawler, _, _ = build(pages, overrides={"max_pages_per_domain": 2})
    result = crawler.crawl("https://example.test/")
    assert len(result) == 2


def test_max_depth_zero():
    pages = {
        "https://example.test/": LINK_PAGE,
        "https://example.test/a": "<html><body><p>page a richer text here</p></body></html>",
    }
    crawler, _, _ = build(pages, overrides={"max_crawl_depth": 0})
    result = crawler.crawl("https://example.test/")
    assert {page.url for page in result} == {"https://example.test/"}


def test_render_fallback_for_short_pages():
    pages = {"https://example.test/": "<html><body></body></html>"}
    renderer = FakeRenderer(available=True)
    crawler, _, _ = build(pages, renderer=renderer)
    result = crawler.crawl("https://example.test/", render=True)
    assert result[0].rendered is True
    assert "Slot Gacor" in result[0].extracted.text
    assert renderer.calls


def test_render_disabled_without_endpoint():
    pages = {"https://example.test/": "<html><body></body></html>"}
    renderer = FakeRenderer(available=False)
    crawler, _, _ = build(pages, renderer=renderer)
    result = crawler.crawl("https://example.test/", render=True)
    assert result[0].rendered is False
    assert renderer.calls == []


def test_robots_disallow_is_skipped():
    pages = {"https://example.test/": "<html><body><p>home</p></body></html>"}
    crawler, _, _ = build(pages, robots="User-agent: *\nDisallow: /")
    result = crawler.crawl("https://example.test/")
    assert result[0].skipped_reason == "diblokir robots.txt"
    assert result[0].html == ""
