"""Live integration tests.

These run only when real credentials or a running Obscura endpoint are present.
They are skipped otherwise and are never counted as passed mocks. Marked with
``live`` so they can be selected with ``pytest -m live``.
"""

from __future__ import annotations

import os

import pytest

from judolint.config import Settings
from judolint.discovery.tavily_provider import TavilyProvider
from judolint.intelligence.deepseek import DeepSeekClient
from judolint.intelligence.tokenharbor import (
    AllowanceService,
    pause_decision,
    select_deepseek_free_model,
)
from judolint.scraping.obscura import cdp_reachable

pytestmark = pytest.mark.live


@pytest.mark.skipif(not os.environ.get("TAVILY_API_KEY"), reason="TAVILY_API_KEY tidak tersedia")
def test_tavily_live_search():
    settings = Settings(tavily_api_key=os.environ["TAVILY_API_KEY"], request_timeout=20)
    provider = TavilyProvider(settings)
    results = provider.search('"slot gacor"', 5)
    assert isinstance(results, list)
    for result in results:
        assert result.url.startswith("http")
    provider.close()


@pytest.mark.skipif(
    not os.environ.get("TOKENHARBOR_API_KEY"), reason="TOKENHARBOR_API_KEY tidak tersedia"
)
def test_tokenharbor_live_allowance():
    settings = Settings(tokenharbor_api_key=os.environ["TOKENHARBOR_API_KEY"])
    service = AllowanceService(settings)
    info = service.status(force=True)
    assert info.available, info.error
    assert isinstance(info.models, list)
    model, source = select_deepseek_free_model(info.models, settings.tokenharbor_model)
    paused, reason = pause_decision(info, model, source)
    # Either a free model is selectable or the reason is explicit.
    assert model is not None or reason is not None
    service.close()


@pytest.mark.skipif(
    not os.environ.get("TOKENHARBOR_API_KEY"), reason="TOKENHARBOR_API_KEY tidak tersedia"
)
def test_deepseek_live_chat():
    settings = Settings(tokenharbor_api_key=os.environ["TOKENHARBOR_API_KEY"])
    allowance = AllowanceService(settings)
    info = allowance.status(force=True)
    model, _source = select_deepseek_free_model(info.models, settings.tokenharbor_model)
    if model is None:
        pytest.skip("tidak ada model DeepSeek free yang tersedia saat ini")

    client = DeepSeekClient(settings)
    response = client.chat(
        model,
        "You return strict JSON only.",
        'Return {"classification":"NON_GAMBLING"} exactly.',
        max_tokens=50,
    )
    assert "NON_GAMBLING" in response.content
    assert response.input_tokens is not None
    client.close()
    allowance.close()


@pytest.mark.skipif(
    not cdp_reachable(os.environ.get("OBSCURA_CDP_URL", "ws://127.0.0.1:9222")),
    reason="endpoint CDP Obscura tidak dapat dijangkau",
)
def test_obscura_live_render():
    settings = Settings(
        obscura_cdp_url=os.environ.get("OBSCURA_CDP_URL", "ws://127.0.0.1:9222"),
        render_enabled=True,
    )
    from judolint.scraping.obscura import ObscuraRenderer

    renderer = ObscuraRenderer(settings)
    page = renderer.render("https://example.com/")
    assert "Example Domain" in page.html or "Example Domain" in page.text
