import uuid

from judolint.constants import ClassificationLabel
from judolint.discovery.base import SearchResult
from judolint.discovery.service import DiscoveryOutcome
from judolint.models import Candidate, CandidateSource, Classification, Evidence, ScrapedPage, SearchQuery
from judolint.pipeline import DiscoveryPipeline
from judolint.scraping.crawler import CrawlPage
from judolint.scraping.extractor import extract_content

OPERATOR_HTML = """
<html><head><title>Slot Gacor</title></head><body>
<h1>Slot Gacor Maxwin</h1>
<p>Situs judi online terpercaya dengan deposit QRIS dan withdraw cepat.</p>
<p>Bonus new member dan jackpot harian.</p>
</body></html>
"""

UNRELATED_HTML = "<html><head><title>Toko</title></head><body><p>Menjual roti segar.</p></body></html>"


class FakeDiscovery:
    def __init__(self, urls):
        self.urls = urls

    def run(self, queries, provider_names, max_results, on_result=None, should_stop=None):
        for query in queries:
            for url in self.urls:
                if on_result:
                    on_result(SearchResult("tavily", query, "judul", url, "cuplikan", 0.5, 1))
        return DiscoveryOutcome(results=[], provider_errors=[])


class FakeCrawler:
    def __init__(self, html_by_url):
        self.html_by_url = html_by_url

    def crawl(self, url, max_pages=None, max_depth=None, render=True, should_stop=None):
        html = self.html_by_url.get(url, UNRELATED_HTML)
        return [
            CrawlPage(
                url=url,
                final_url=url,
                status=200,
                content_type="text/html",
                html=html,
                extracted=extract_content(html, url),
                rendered=False,
                depth=0,
            )
        ]


class FakeRenderer:
    def is_available(self):
        return False


class FakeAI:
    def is_configured(self):
        return False


class FakeSubdomains:
    def enumerate(self, host, limit=None):
        return [f"login.{host}", f"rtp.{host}"]


class FakeServices:
    def __init__(self, settings, discovery, crawler, allowance):
        self.settings = settings
        self.discovery = discovery
        self.crawler = crawler
        self.allowance = allowance
        self.ai_client = FakeAI()
        self.renderer = FakeRenderer()
        self.subdomains = FakeSubdomains()


def make_job(session, **options):
    from judolint.models import DiscoveryJob

    job = DiscoveryJob(
        id=str(uuid.uuid4()),
        state="RUNNING",
        requested_state="RUNNING",
        providers=["tavily"],
        options={
            "categories": ["direct"],
            "query_limit": options.get("query_limit", 2),
            "max_results": 10,
            "scrape": options.get("scrape", True),
            "analyze": options.get("analyze", True),
            "render": options.get("render", False),
            "expand_subdomains": options.get("expand_subdomains", False),
        },
        stats={},
    )
    session.add(job)
    session.commit()
    return job


def test_pipeline_end_to_end(session, settings, monkeypatch):
    urls = ["https://judi.test/", "https://toko.test/"]
    discovery = FakeDiscovery(urls)
    crawler = FakeCrawler(
        {
            "https://judi.test/": OPERATOR_HTML,
            "https://toko.test/": UNRELATED_HTML,
        }
    )
    from tests.test_classifier import FakeAllowance

    services = FakeServices(settings, discovery, crawler, FakeAllowance(available=False))
    job = make_job(session)
    pipeline = DiscoveryPipeline(services, session)
    pipeline.run(job, control=lambda: None, progress=lambda message: None)
    session.commit()

    assert job.stats["unique_candidates"] == 2
    assert job.stats["scraped_pages"] >= 2

    candidates = {c.normalized_url: c for c in session.query(Candidate).all()}
    assert set(candidates) == {"judi.test", "toko.test"}
    assert candidates["judi.test"].source_count == 2

    assert session.query(SearchQuery).count() > 0
    assert session.query(CandidateSource).count() == 4

    classifications = {c.candidate_id: c for c in session.query(Classification).all()}
    judicial = classifications[candidates["judi.test"].id]
    assert judicial.classification == ClassificationLabel.HIGH_CONFIDENCE_GAMBLING
    assert judicial.requires_human_review is True

    assert session.query(Evidence).count() > 0
    assert session.query(ScrapedPage).count() == 2


def test_pipeline_dedup_same_url_multiple_queries(session, settings):
    discovery = FakeDiscovery(["https://satu.test/"])
    crawler = FakeCrawler({"https://satu.test/": UNRELATED_HTML})
    from tests.test_classifier import FakeAllowance

    services = FakeServices(settings, discovery, crawler, FakeAllowance(available=False))
    job = make_job(session, query_limit=3, scrape=False)
    pipeline = DiscoveryPipeline(services, session)
    pipeline.run(job, control=lambda: None, progress=lambda message: None)
    session.commit()

    assert session.query(Candidate).count() == 1
    candidate = session.query(Candidate).first()
    assert candidate.source_count == 3


def test_pipeline_scrape_disabled(session, settings):
    discovery = FakeDiscovery(["https://satu.test/"])
    crawler = FakeCrawler({})
    from tests.test_classifier import FakeAllowance

    services = FakeServices(settings, discovery, crawler, FakeAllowance(available=False))
    job = make_job(session, scrape=False, query_limit=1)
    pipeline = DiscoveryPipeline(services, session)
    pipeline.run(job, control=lambda: None, progress=lambda message: None)
    session.commit()

    assert session.query(Candidate).count() == 1
    assert session.query(ScrapedPage).count() == 0


class MetadataDiscovery:
    def run(self, queries, provider_names, max_results, on_result=None, should_stop=None):
        if on_result:
            on_result(
                SearchResult(
                    "tavily",
                    queries[0],
                    "Slot Gacor Maxwin",
                    "https://gacor.test/",
                    "Situs judi online deposit QRIS dan withdraw setiap hari",
                    0.5,
                    1,
                )
            )
        return DiscoveryOutcome(results=[], provider_errors=[])


class EmptyCrawler:
    def crawl(self, url, max_pages=None, max_depth=None, render=True, should_stop=None):
        return []


def test_pipeline_metadata_fallback(session, settings):
    from tests.test_classifier import FakeAllowance

    services = FakeServices(settings, MetadataDiscovery(), EmptyCrawler(), FakeAllowance(available=False))
    job = make_job(session, query_limit=1)
    pipeline = DiscoveryPipeline(services, session)
    pipeline.run(job, control=lambda: None, progress=lambda message: None)
    session.commit()

    candidate = session.query(Candidate).one()
    classification = (
        session.query(Classification)
        .filter_by(candidate_id=candidate.id, is_current=True)
        .one()
    )
    assert classification.classification == ClassificationLabel.HIGH_CONFIDENCE_GAMBLING
    assert classification.source == "rules"
    assert any(item.kind == "search_result" for item in session.query(Evidence).all())


def test_pipeline_subdomain_expansion(session, settings):
    from tests.test_classifier import FakeAllowance

    discovery = FakeDiscovery(["https://induk.test/"])
    crawler = FakeCrawler({})
    services = FakeServices(settings, discovery, crawler, FakeAllowance(available=False))
    job = make_job(session, scrape=False, query_limit=1, expand_subdomains=True)
    pipeline = DiscoveryPipeline(services, session)
    pipeline.run(job, control=lambda: None, progress=lambda message: None)
    session.commit()

    hosts = {candidate.host for candidate in session.query(Candidate).all()}
    assert "induk.test" in hosts
    assert "login.induk.test" in hosts
    assert "rtp.induk.test" in hosts
    assert job.stats["subdomains_added"] == 2
