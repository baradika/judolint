"""SSRF protection for HTTP and browser navigation targets.

Every outbound target, including each redirect hop, is validated before use.
A host that resolves to a non-global address (loopback, private, link-local,
reserved, multicast, unspecified, shared) is refused unless private access has
been explicitly enabled for a trusted local deployment.
"""

from __future__ import annotations

import ipaddress
import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

from .normalization import ALLOWED_SCHEMES

METADATA_HOSTS = {
    "169.254.169.254",
    "metadata.google.internal",
    "100.100.100.100",
}


class UnsafeTargetError(ValueError):
    """Raised when a target fails scheme, host, or address validation."""


@dataclass(frozen=True)
class ResolvedTarget:
    url: str
    scheme: str
    host: str
    port: int
    addresses: tuple[str, ...]


def _ip_is_allowed(ip: ipaddress.IPv4Address | ipaddress.IPv6Address) -> bool:
    return bool(ip.is_global)


def resolve_host(host: str) -> tuple[str, ...]:
    try:
        infos = socket.getaddrinfo(host, None, proto=socket.IPPROTO_TCP)
    except socket.gaierror as exc:
        raise UnsafeTargetError(f"gagal resolusi DNS untuk {host!r}: {exc}") from exc
    addresses = sorted({info[4][0] for info in infos})
    if not addresses:
        raise UnsafeTargetError(f"tidak ada alamat IP untuk {host!r}")
    return tuple(addresses)


def validate_target(url: str, allow_private: bool = False) -> ResolvedTarget:
    """Validate a single target URL. Raises UnsafeTargetError when unsafe."""
    parts = urlsplit(url.strip())
    scheme = parts.scheme.lower()
    if scheme not in ALLOWED_SCHEMES:
        raise UnsafeTargetError(f"skema tidak diizinkan: {scheme or 'kosong'!r}")
    if "@" in parts.netloc:
        raise UnsafeTargetError("URL mengandung kredensial pengguna")
    host = parts.hostname
    if not host:
        raise UnsafeTargetError("hostname tidak ditemukan")

    port = parts.port or (443 if scheme == "https" else 80)
    if allow_private:
        return ResolvedTarget(url, scheme, host, port, ())

    lower_host = host.lower()
    if lower_host in METADATA_HOSTS:
        raise UnsafeTargetError("target mengarah ke endpoint metadata cloud")

    try:
        literal = ipaddress.ip_address(host)
        candidates: list[str] = [str(literal)]
    except ValueError:
        candidates = list(resolve_host(host))

    blocked = [
        addr
        for addr in candidates
        if not _ip_is_allowed(ipaddress.ip_address(addr))
    ]
    if blocked:
        raise UnsafeTargetError(
            f"host {host!r} mengarah ke alamat non-publik: {', '.join(blocked)}"
        )
    return ResolvedTarget(url, scheme, host, port, tuple(candidates))


def is_safe_target(url: str, allow_private: bool = False) -> tuple[bool, str | None]:
    try:
        validate_target(url, allow_private=allow_private)
        return True, None
    except UnsafeTargetError as exc:
        return False, str(exc)
