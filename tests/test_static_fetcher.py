import socket

import httpx

from judolint import url_safety
from judolint.config import Settings
from judolint.scraping.static import StaticFetcher


def make_settings(allow_private=True):
    return Settings(
        database_url="sqlite:///:memory:",
        allow_private_network=allow_private,
        request_timeout=5,
        max_response_bytes=1000,
        max_redirects=3,
    )


def test_basic_fetch():
    def handler(request):
        return httpx.Response(
            200, headers={"content-type": "text/html; charset=utf-8"}, text="<title>Hi</title>"
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    fetcher = StaticFetcher(make_settings(), client=client)
    result = fetcher.fetch("http://example.com/")
    assert result.status == 200
    assert "Hi" in result.html
    assert result.content_type == "text/html"
    assert result.error is None


def test_redirect_chain_recorded():
    def handler(request):
        if request.url.path == "/":
            return httpx.Response(302, headers={"location": "/next"})
        return httpx.Response(200, headers={"content-type": "text/html"}, text="page")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    fetcher = StaticFetcher(make_settings(), client=client)
    result = fetcher.fetch("http://example.com/")
    assert result.final_url.endswith("/next")
    assert result.redirect_chain == ["http://example.com/"]


def test_content_type_skipped():
    def handler(request):
        return httpx.Response(
            200, headers={"content-type": "application/pdf"}, content=b"%PDF-1.4"
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    fetcher = StaticFetcher(make_settings(), client=client)
    result = fetcher.fetch("http://example.com/file.pdf")
    assert result.skipped_reason and "tipe konten" in result.skipped_reason


def test_size_limit_enforced():
    def handler(request):
        return httpx.Response(
            200, headers={"content-type": "text/html"}, content=b"x" * 5000
        )

    client = httpx.Client(transport=httpx.MockTransport(handler))
    fetcher = StaticFetcher(make_settings(), client=client)
    result = fetcher.fetch("http://example.com/big")
    assert result.skipped_reason and "ukuran" in result.skipped_reason


def test_network_error_is_reported():
    def handler(request):
        raise httpx.ConnectError("boom")

    client = httpx.Client(transport=httpx.MockTransport(handler))
    fetcher = StaticFetcher(make_settings(), client=client)
    result = fetcher.fetch("http://example.com/")
    assert result.error


def test_redirect_to_private_ip_blocked(monkeypatch):
    def fake_getaddrinfo(host, port, *args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]

    monkeypatch.setattr(url_safety.socket, "getaddrinfo", fake_getaddrinfo)

    def handler(request):
        return httpx.Response(302, headers={"location": "http://10.0.0.9/secret"})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    fetcher = StaticFetcher(make_settings(allow_private=False), client=client)
    result = fetcher.fetch("http://example.com/")
    assert result.error and "non-publik" in result.error
    assert result.status is None
