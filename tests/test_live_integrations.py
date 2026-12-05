"""Live integration tests.

These run only when real credentials or a running Obscura endpoint are present.
Credentials are read from the local ``.env`` file (or the process environment),
not from the unit-test fixtures, which deliberately force them empty.

Run with: ``pytest -m live -q``. Skipped otherwise and never counted as
passed mocks. Marked with ``live``.
"""

from __future__ import annotations

import os

import pytest
from dotenv import dotenv_values

from judolint.config import Settings
from judolint.discovery.tavily_provider import TavilyProvider
from judolint.discovery.searxng_provider import SearxNGProvider
from judolint.intelligence.deepseek import DeepSeekClient
from judolint.intelligence.tokenharbor import (
    AllowanceService,
    pause_decision,
    select_deepseek_free_model,
)
from judolint.scraping.obscura import cdp_reachable

_ENV = dotenv_values(".env")


def _cred(name: str, default: str = "") -> str:
    return _ENV.get(name) or os.environ.get(name) or default


TAVILY_API_KEY = _cred("TAVILY_API_KEY")
SEARXNG_BASE_URL = _cred("SEARXNG_BASE_URL")
TOKENHARBOR_API_KEY = _cred("TOKENHARBOR_API_KEY")
TOKENHARBOR_BASE_URL = _cred("TOKENHARBOR_BASE_URL", "https://tokenharbor.ai/v1")
TOKENHARBOR_MODEL = _cred("TOKENHARBOR_MODEL")
OBSCURA_CDP_URL = _cred("OBSCURA_CDP_URL", "ws://127.0.0.1:9222")

pytestmark = pytest.mark.live


def tokenharbor_settings() -> Settings:
    return Settings(
        tokenharbor_base_url=TOKENHARBOR_BASE_URL,
        tokenharbor_api_key=TOKENHARBOR_API_KEY,
        tokenharbor_model=TOKENHARBOR_MODEL,
    )


@pytest.mark.skipif(not TAVILY_API_KEY, reason="TAVILY_API_KEY tidak tersedia di .env")
def test_tavily_live_search():
    settings = Settings(tavily_api_key=TAVILY_API_KEY, request_timeout=20)
    provider = TavilyProvider(settings)
    try:
        results = provider.search('"slot gacor"', 5)
        assert isinstance(results, list)
        for result in results:
            assert result.url.startswith("http")
    finally:
        provider.close()


@pytest.mark.skipif(not SEARXNG_BASE_URL, reason="SEARXNG_BASE_URL tidak tersedia di .env")
def test_searxng_live_search():
    settings = Settings(searxng_base_url=SEARXNG_BASE_URL, request_timeout=20)
    provider = SearxNGProvider(settings)
    try:
        results = provider.search('"slot gacor"', 5)
        assert isinstance(results, list)
        for result in results:
            assert result.url.startswith("http")
    finally:
        provider.close()


@pytest.mark.skipif(
    not TOKENHARBOR_API_KEY, reason="TOKENHARBOR_API_KEY tidak tersedia di .env"
)
def test_tokenharbor_live_allowance():
    service = AllowanceService(tokenharbor_settings())
    try:
        info = service.status(force=True)
        assert info.available, info.error
        assert isinstance(info.models, list)
        model, source = select_deepseek_free_model(info.models, TOKENHARBOR_MODEL)
        paused, reason = pause_decision(info, model, source)
        assert model is not None or reason is not None
    finally:
        service.close()


@pytest.mark.skipif(
    not TOKENHARBOR_API_KEY, reason="TOKENHARBOR_API_KEY tidak tersedia di .env"
)
def test_deepseek_live_chat():
    settings = tokenharbor_settings()
    allowance = AllowanceService(settings)
    try:
        info = allowance.status(force=True)
        model, _source = select_deepseek_free_model(info.models, settings.tokenharbor_model)
        if model is None:
            pytest.skip("tidak ada model DeepSeek free yang tersedia saat ini")

        client = DeepSeekClient(settings)
        try:
            response = client.chat(
                model,
                "You return strict JSON only.",
                'Return {"classification":"NON_GAMBLING"} exactly.',
                max_tokens=50,
            )
            assert "NON_GAMBLING" in response.content
            assert response.input_tokens is not None
        finally:
            client.close()
    finally:
        allowance.close()


@pytest.mark.skipif(
    not cdp_reachable(OBSCURA_CDP_URL), reason="endpoint CDP Obscura tidak dapat dijangkau"
)
def test_obscura_live_render():
    settings = Settings(obscura_cdp_url=OBSCURA_CDP_URL, render_enabled=True)
    from judolint.scraping.obscura import ObscuraRenderer

    renderer = ObscuraRenderer(settings)
    page = renderer.render("https://example.com/")
    assert "Example Domain" in page.html or "Example Domain" in page.text
