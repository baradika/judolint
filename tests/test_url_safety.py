import socket

import pytest

from judolint import url_safety
from judolint.url_safety import UnsafeTargetError, is_safe_target, validate_target


def test_blocked_scheme():
    with pytest.raises(UnsafeTargetError):
        validate_target("file:///etc/passwd")


def test_credentials_rejected():
    with pytest.raises(UnsafeTargetError):
        validate_target("http://user:pass@example.com")


def test_loopback_literal_blocked():
    with pytest.raises(UnsafeTargetError):
        validate_target("http://127.0.0.1/")


def test_private_literal_blocked():
    with pytest.raises(UnsafeTargetError):
        validate_target("http://10.0.0.5/")


def test_link_local_and_metadata_blocked():
    with pytest.raises(UnsafeTargetError):
        validate_target("http://169.254.169.254/latest/meta-data/")


def test_metadata_hostname_blocked():
    with pytest.raises(UnsafeTargetError):
        validate_target("http://metadata.google.internal/")


def test_public_literal_allowed():
    target = validate_target("http://93.184.216.34/")
    assert target.host == "93.184.216.34"


def test_allow_private_flag_short_circuits():
    target = validate_target("http://127.0.0.1/", allow_private=True)
    assert target.port == 80


def test_resolution_to_private_blocked(monkeypatch):
    def fake_getaddrinfo(host, port, *args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("10.1.2.3", 0))]

    monkeypatch.setattr(url_safety.socket, "getaddrinfo", fake_getaddrinfo)
    ok, reason = is_safe_target("http://internal.example.com/")
    assert not ok
    assert "non-publik" in reason


def test_resolution_to_public_allowed(monkeypatch):
    def fake_getaddrinfo(host, port, *args, **kwargs):
        return [(socket.AF_INET, socket.SOCK_STREAM, 6, "", ("93.184.216.34", 0))]

    monkeypatch.setattr(url_safety.socket, "getaddrinfo", fake_getaddrinfo)
    ok, reason = is_safe_target("http://example.com/")
    assert ok, reason
