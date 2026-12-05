import uuid

from judolint.discovery.base import SearchResult
from judolint.discovery.service import DiscoveryOutcome
from judolint.models import Candidate, DiscoveredURL
from judolint.pipeline import DiscoveryPipeline


class SingleResultDiscovery:
    def run(self, queries, provider_names, max_results, on_result=None, should_stop=None):
        for query in queries:
            if on_result:
                on_result(SearchResult("tavily", query, "t", "https://sama.test/", "s", 0.1, 1))
        return DiscoveryOutcome(results=[], provider_errors=[])


class NoOpCrawler:
    def crawl(self, url, max_pages=None, max_depth=None, render=True, should_stop=None):
        return []


class FakeServices:
    def __init__(self, settings):
        from tests.test_classifier import FakeAllowance

        self.settings = settings
        self.discovery = SingleResultDiscovery()
        self.crawler = NoOpCrawler()
        self.allowance = FakeAllowance(available=False)
        self.renderer = type("R", (), {"is_available": lambda self: False})()
        self.ai_client = type("A", (), {"is_configured": lambda self: False})()


def make_job(session):
    from judolint.models import DiscoveryJob

    job = DiscoveryJob(
        id=str(uuid.uuid4()),
        state="RUNNING",
        requested_state="RUNNING",
        providers=["tavily"],
        options={"categories": ["direct"], "query_limit": 1, "scrape": False},
        stats={},
    )
    session.add(job)
    session.commit()
    return job


def test_rerun_job_is_idempotent(session, settings):
    job = make_job(session)
    services = FakeServices(settings)
    pipeline = DiscoveryPipeline(services, session)
    pipeline.run(job, control=lambda: None, progress=lambda message: None)
    session.commit()
    first_count = session.query(DiscoveredURL).count()
    assert first_count == 1

    # Simulate a resume/retry that re-runs the same job.
    pipeline.run(job, control=lambda: None, progress=lambda message: None)
    session.commit()
    assert session.query(DiscoveredURL).count() == first_count
    assert session.query(Candidate).count() == 1
