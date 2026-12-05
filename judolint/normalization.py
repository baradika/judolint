"""Competition URL normalization and submission validation.

The IMPHNEN rules record an entry by dropping the scheme, a leading ``www.``,
domain case, the query string, the fragment, and a trailing slash, while
keeping the path (case-sensitive) and distinct subdomains. Submission entries
must be http or https, use no port, contain no credentials, be neither an IP
address nor localhost, and be at most 300 characters.
"""

from __future__ import annotations

import ipaddress
from dataclasses import dataclass
from urllib.parse import urlsplit

MAX_SUBMISSION_LENGTH = 300
ALLOWED_SCHEMES = {"http", "https"}


class InvalidURLError(ValueError):
    """Raised when a URL cannot be parsed or normalized."""


@dataclass(frozen=True)
class NormalizedURL:
    original: str
    normalized: str
    host: str
    path: str
    scheme: str
    fetch_url: str
    has_port: bool


def _split(url: str):
    text = url.strip()
    if "://" not in text:
        text = f"https://{text}"
    parts = urlsplit(text)
    if not parts.hostname:
        raise InvalidURLError(f"hostname tidak ditemukan pada URL: {url!r}")
    return parts


def normalize_url(url: str) -> NormalizedURL:
    """Return the competition comparison form plus the fields needed to fetch."""
    parts = _split(url)
    scheme = parts.scheme.lower()
    host = (parts.hostname or "").lower().rstrip(".")
    if host.startswith("www."):
        host = host[4:]
    path = parts.path or ""
    if path != "/":
        path = path.rstrip("/")
    else:
        path = ""

    host_with_port = host
    has_port = parts.port is not None
    if has_port:
        host_with_port = f"{host}:{parts.port}"

    normalized = host_with_port + path
    if not normalized:
        raise InvalidURLError(f"URL tidak menghasilkan bentuk yang valid: {url!r}")

    fetch_scheme = scheme if scheme in ALLOWED_SCHEMES else "https"
    netloc = parts.netloc if scheme in ALLOWED_SCHEMES else host_with_port
    fetch_url = f"{fetch_scheme}://{netloc}{parts.path or '/'}"
    if parts.query:
        fetch_url += f"?{parts.query}"

    return NormalizedURL(
        original=url,
        normalized=normalized,
        host=host,
        path=path or "/",
        scheme=scheme,
        fetch_url=fetch_url,
        has_port=has_port,
    )


def _is_ip_literal(host: str) -> bool:
    try:
        ipaddress.ip_address(host)
        return True
    except ValueError:
        return False


def _is_localhost(host: str) -> bool:
    host = host.rstrip(".").lower()
    return host == "localhost" or host.endswith(".localhost")


def validate_submission_url(url: str) -> tuple[bool, str | None]:
    """Validate one URL against the competition submission format."""
    if not url or not url.strip():
        return False, "URL kosong"
    candidate = url.strip()
    if len(candidate) > MAX_SUBMISSION_LENGTH:
        return False, f"URL melebihi {MAX_SUBMISSION_LENGTH} karakter"
    try:
        parts = urlsplit(candidate)
    except ValueError as exc:
        return False, f"URL tidak bisa diparse: {exc}"

    if parts.scheme.lower() not in ALLOWED_SCHEMES:
        return False, "Skema harus http atau https"
    if not parts.hostname:
        return False, "Hostname tidak ditemukan"
    if "@" in parts.netloc:
        return False, "URL mengandung kredensial pengguna"
    if parts.port is not None:
        return False, "URL mengandung port eksplisit"
    host = parts.hostname.lower()
    if _is_ip_literal(host):
        return False, "URL berupa alamat IP"
    if _is_localhost(host):
        return False, "Hostname localhost tidak diperbolehkan"
    if any(ch.isspace() for ch in candidate):
        return False, "URL mengandung spasi"
    return True, None


def submission_key(url: str) -> str:
    """Return the competition comparison key. Raises InvalidURLError if invalid."""
    return normalize_url(url).normalized
