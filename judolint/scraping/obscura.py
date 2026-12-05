"""Obscura browser rendering through the Chrome DevTools Protocol.

Obscura exposes a CDP endpoint that Playwright connects to with
``connectOverCDP``. Rendering is optional: when the endpoint is unreachable the
scraper falls back to static HTTP fetching. Subresource requests are validated
against the same SSRF policy as navigation.
"""

from __future__ import annotations

import socket
from dataclasses import dataclass
from urllib.parse import urlsplit

from ..config import Settings
from ..url_safety import UnsafeTargetError, validate_target


@dataclass
class RenderedPage:
    url: str
    final_url: str
    status: int | None
    title: str
    html: str
    text: str
    screenshot_path: str | None = None
    error: str | None = None


class ObscuraUnavailable(RuntimeError):
    pass


def _cdp_host_port(cdp_url: str) -> tuple[str, int]:
    parts = urlsplit(cdp_url)
    host = parts.hostname or "127.0.0.1"
    port = parts.port or 9222
    return host, port


def cdp_reachable(cdp_url: str, timeout: float = 1.0) -> bool:
    host, port = _cdp_host_port(cdp_url)
    try:
        with socket.create_connection((host, port), timeout=timeout):
            return True
    except OSError:
        return False


class ObscuraRenderer:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings

    @property
    def enabled(self) -> bool:
        return self.settings.render_enabled

    def is_available(self) -> bool:
        return self.enabled and cdp_reachable(self.settings.obscura_cdp_url)

    def render(self, url: str, screenshot_path: str | None = None) -> RenderedPage:
        if not self.enabled:
            raise ObscuraUnavailable("rendering dinonaktifkan oleh konfigurasi")
        validate_target(url, allow_private=self.settings.allow_private_network)
        if not cdp_reachable(self.settings.obscura_cdp_url):
            raise ObscuraUnavailable(
                f"CDP Obscura tidak dapat dijangkau di {self.settings.obscura_cdp_url}"
            )

        from playwright.sync_api import sync_playwright

        allow_private = self.settings.allow_private_network
        timeout_ms = self.settings.render_timeout * 1000

        with sync_playwright() as playwright:
            connect_kwargs = {}
            if self.settings.obscura_cdp_token:
                connect_kwargs["headers"] = {
                    "Authorization": f"Bearer {self.settings.obscura_cdp_token}"
                }
            browser = playwright.chromium.connect_over_cdp(
                self.settings.obscura_cdp_url, **connect_kwargs
            )
            context = browser.new_context()
            page = context.new_page()

            blocked: list[str] = []

            def guard(route) -> None:
                request_url = route.request.url
                if request_url.startswith(("data:", "blob:", "about:")):
                    route.continue_()
                    return
                try:
                    validate_target(request_url, allow_private=allow_private)
                    route.continue_()
                except UnsafeTargetError:
                    blocked.append(request_url)
                    route.abort()

            page.route("**/*", guard)
            try:
                response = page.goto(url, timeout=timeout_ms, wait_until="load")
                status = response.status if response is not None else None
                title = page.title()
                html = page.content()
                text = page.evaluate("() => (document.body ? document.body.innerText : '')")
                final_url = page.url
                if screenshot_path:
                    page.screenshot(path=screenshot_path, full_page=True)
                return RenderedPage(
                    url=url,
                    final_url=final_url,
                    status=status,
                    title=title or "",
                    html=html,
                    text=text or "",
                    screenshot_path=screenshot_path,
                )
            finally:
                context.close()
                browser.close()


def obscura_status(settings: Settings) -> tuple[bool, str | None]:
    if not settings.render_enabled:
        return False, "rendering dinonaktifkan"
    if cdp_reachable(settings.obscura_cdp_url):
        return True, None
    return False, f"CDP tidak terjangkau di {settings.obscura_cdp_url}"
