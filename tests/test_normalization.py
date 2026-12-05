import pytest

from judolint.normalization import (
    InvalidURLError,
    normalize_url,
    submission_key,
    validate_submission_url,
)


@pytest.mark.parametrize(
    "raw,expected",
    [
        ("https://www.TokoBudi.id/?utm=ig#promo", "tokobudi.id"),
        ("http://TOKOBUDI.id/", "tokobudi.id"),
        ("https://tokobudi.id", "tokobudi.id"),
        ("https://tokobudi.id/", "tokobudi.id"),
        ("https://tokobudi.id/produk", "tokobudi.id/produk"),
        ("https://tokobudi.id/produk/", "tokobudi.id/produk"),
        ("https://tokobudi.id/produk?ref=ig", "tokobudi.id/produk"),
        ("https://blog.tokobudi.id/produk", "blog.tokobudi.id/produk"),
        ("https://WWW.Example.COM/A/B/", "example.com/A/B"),
    ],
)
def test_normalize(raw, expected):
    assert normalize_url(raw).normalized == expected


def test_scheme_invariance():
    assert submission_key("http://x.id/a") == submission_key("https://x.id/a")


def test_www_invariance():
    assert submission_key("https://www.x.id/a") == submission_key("https://x.id/a")


def test_query_and_fragment_removed():
    assert submission_key("https://x.id/a?b=1#c") == "x.id/a"


def test_path_is_case_sensitive():
    assert submission_key("https://x.id/Produk") != submission_key("https://x.id/produk")


def test_subdomains_are_distinct():
    assert submission_key("https://blog.x.id") != submission_key("https://x.id")


def test_trailing_slash_removed():
    assert submission_key("https://x.id/a/b/") == "x.id/a/b"


def test_fetch_url_keeps_query():
    result = normalize_url("https://x.id/a?page=2")
    assert result.fetch_url == "https://x.id/a?page=2"


def test_invalid_host_raises():
    with pytest.raises(InvalidURLError):
        normalize_url("https:///nohost")


@pytest.mark.parametrize(
    "url",
    [
        "https://example.com/path",
        "http://example.com",
        "https://sub.example.co.id/a",
    ],
)
def test_valid_submission(url):
    ok, reason = validate_submission_url(url)
    assert ok, reason


@pytest.mark.parametrize(
    "url,reason_fragment",
    [
        ("http://1.2.3.4/", "IP"),
        ("https://127.0.0.1/", "IP"),
        ("http://localhost/", "localhost"),
        ("https://example.com:8080/", "port"),
        ("https://user:pass@example.com/", "kredensial"),
        ("ftp://example.com/", "Skema"),
        ("file:///etc/passwd", "Skema"),
        ("https://" + "a" * 400 + ".com/", "300"),
    ],
)
def test_invalid_submission(url, reason_fragment):
    ok, reason = validate_submission_url(url)
    assert not ok
    assert reason and reason_fragment in reason
