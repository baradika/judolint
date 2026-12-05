import httpx
import pytest

from judolint.config import Settings
from judolint.discovery.base import SearchProviderError, SearchResult
from judolint.discovery.searxng_provider import SearxNGProvider
from judolint.discovery.service import DiscoveryService
from judolint.discovery.tavily_provider import TavilyProvider


def tavily_settings(**overrides):
    base = dict(
        database_url="sqlite:///:memory:",
        tavily_api_key="tvly-test",
        tavily_search_depth="basic",
        request_timeout=5,
    )
    base.update(overrides)
    return Settings(**base)


def test_tavily_missing_key_unavailable():
    provider = TavilyProvider(Settings(database_url="sqlite:///:memory:", tavily_api_key=""))
    available, reason = provider.is_available()
    assert available is False
    assert "TAVILY_API_KEY" in reason
    with pytest.raises(SearchProviderError):
        provider.search("slot", 5)


def test_tavily_parses_results():
    def handler(request):
        assert request.headers["authorization"] == "Bearer tvly-test"
        return httpx.Response(
            200,
            json={
                "results": [
                    {"title": "A", "url": "https://a.test/", "content": "snippet", "score": 0.9},
                    {"title": "B", "url": "https://b.test/", "content": "x"},
                ]
            },
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = TavilyProvider(tavily_settings(), client=client)
    results = provider.search("slot gacor", 10)
    assert len(results) == 2
    assert results[0].provider == "tavily"
    assert results[0].rank == 1
    assert results[0].score == 0.9
    assert results[1].score is None


def test_tavily_auth_error():
    def handler(request):
        return httpx.Response(401, json={"error": "unauthorized"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = TavilyProvider(tavily_settings(), client=client)
    with pytest.raises(SearchProviderError):
        provider.search("slot", 5)


def test_tavily_rate_limit_then_success(monkeypatch):
    monkeypatch.setattr("judolint.discovery.base.time.sleep", lambda *_: None)
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "1"}, json={})
        return httpx.Response(200, json={"results": [{"title": "A", "url": "https://a.test/"}]})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = TavilyProvider(tavily_settings(), client=client)
    results = provider.search("slot", 5)
    assert calls["n"] == 2
    assert results[0].url == "https://a.test/"


def test_searxng_unavailable_without_base():
    provider = SearxNGProvider(Settings(database_url="sqlite:///:memory:", searxng_base_url=""))
    available, reason = provider.is_available()
    assert available is False
    assert "SEARXNG_BASE_URL" in reason


def test_searxng_parses_results():
    def handler(request):
        assert request.url.params["format"] == "json"
        return httpx.Response(
            200,
            json={"results": [{"title": "T", "url": "https://s.test/", "content": "c", "score": 1.2}]},
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = SearxNGProvider(
        Settings(database_url="sqlite:///:memory:", searxng_base_url="http://searx.local"),
        client=client,
    )
    results = provider.search("togel", 5)
    assert results[0].provider == "searxng"
    assert results[0].score == 1.2


def test_searxng_json_disabled():
    def handler(request):
        return httpx.Response(403)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    provider = SearxNGProvider(
        Settings(database_url="sqlite:///:memory:", searxng_base_url="http://searx.local"),
        client=client,
    )
    with pytest.raises(SearchProviderError):
        provider.search("togel", 5)


class FakeProvider:
    provider_type = "fake"

    def __init__(self, name, results=None, error=None):
        self.name = name
        self._results = results or []
        self._error = error

    def is_available(self):
        return True, None

    def search(self, query, max_results):
        if self._error:
            raise self._error
        return [
            SearchResult(self.name, query, r, r, "", None, i)
            for i, r in enumerate(self._results, start=1)
        ]


def test_discovery_service_aggregates(monkeypatch):
    monkeypatch.setattr("judolint.discovery.service.time.sleep", lambda *_: None)
    provider = FakeProvider("fake", results=["https://a.test/", "https://b.test/"])
    service = DiscoveryService(tavily_settings(), {"fake": provider})
    collected = []
    outcome = service.run(["q1", "q2"], ["fake"], 10, on_result=collected.append)
    assert outcome.queries_run == 2
    assert len(outcome.results) == 4
    assert len(collected) == 4


def test_discovery_service_records_provider_error(monkeypatch):
    monkeypatch.setattr("judolint.discovery.service.time.sleep", lambda *_: None)
    provider = FakeProvider("bad", error=SearchProviderError("boom"))
    service = DiscoveryService(tavily_settings(), {"bad": provider})
    outcome = service.run(["q"], ["bad"], 10)
    assert outcome.provider_errors == [("bad", "boom")]
    assert outcome.results == []


def test_discovery_service_no_provider(monkeypatch):
    service = DiscoveryService(tavily_settings(), {})
    outcome = service.run(["q"], ["tavily"], 10)
    assert outcome.provider_errors


def test_subdomain_enumerator_parses_crtsh():
    from judolint.discovery.subdomains import SubdomainEnumerator

    def handler(request):
        return httpx.Response(
            200,
            json=[
                {"name_value": "login.situs.test\nwww.situs.test"},
                {"name_value": "*.rtp.situs.test"},
                {"name_value": "other.test"},
            ],
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    enumerator = SubdomainEnumerator(Settings(database_url="sqlite:///:memory:"), client=client)
    assert enumerator.enumerate("situs.test") == [
        "login.situs.test",
        "rtp.situs.test",
        "www.situs.test",
    ]


def test_subdomain_enumerator_handles_failure():
    from judolint.discovery.subdomains import SubdomainEnumerator

    client = httpx.Client(transport=httpx.MockTransport(lambda request: httpx.Response(500)))
    enumerator = SubdomainEnumerator(Settings(database_url="sqlite:///:memory:"), client=client)
    assert enumerator.enumerate("situs.test") == []
