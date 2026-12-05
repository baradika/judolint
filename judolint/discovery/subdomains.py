"""Subdomain enumeration from public Certificate Transparency logs."""

from __future__ import annotations

import httpx

from ..config import Settings
from .base import request_with_retries

CRT_SH_ENDPOINT = "https://crt.sh/"

INFRA_LABELS = {
    "mail",
    "smtp",
    "imap",
    "pop",
    "pop3",
    "webmail",
    "cpanel",
    "cpcalendars",
    "cpcontacts",
    "webdisk",
    "ftp",
    "ns1",
    "ns2",
    "ns3",
    "autodiscover",
    "dns",
    "mx",
    "vpn",
}


def _is_infra(name: str) -> bool:
    label = name.split(".", 1)[0]
    return name.startswith("_") or label in INFRA_LABELS


class SubdomainEnumerator:
    name = "crt.sh"
    provider_type = "certificate_transparency"

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self._owns_client = client is None
        self.client = client or httpx.Client(timeout=settings.request_timeout)

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def enumerate(self, domain: str, limit: int | None = None) -> list[str]:
        limit = limit or self.settings.subdomain_max_per_domain
        domain = domain.lower().strip().lstrip("*.")
        if not domain:
            return []
        try:
            response = request_with_retries(
                self.client,
                "GET",
                CRT_SH_ENDPOINT,
                max_retries=2,
                params={"q": f"%.{domain}", "output": "json"},
            )
        except Exception:  # noqa: BLE001 - enumeration is best effort
            return []
        if response.status_code != 200:
            return []
        try:
            entries = response.json()
        except ValueError:
            return []

        names: set[str] = set()
        for entry in entries:
            for raw in str(entry.get("name_value", "")).splitlines():
                name = raw.strip().lower().lstrip("*.")
                if name.endswith(f".{domain}") and name != domain and not _is_infra(name):
                    names.add(name)
        return sorted(names)[:limit]
