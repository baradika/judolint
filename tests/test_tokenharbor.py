import httpx

from judolint.config import Settings
from judolint.intelligence.tokenharbor import (
    AllowanceService,
    allowance_endpoint,
    pause_decision,
    select_deepseek_free_model,
)

SAMPLE = {
    "plan_name": "Office Pass",
    "on_plan": True,
    "plan_used_pct": 37,
    "plan_exhausted": False,
    "used_pct": 12,
    "exhausted": False,
    "activated": True,
    "period_started_at": "2026-11-05T09:12:44.512+00:00",
    "period_ends_at": "2026-11-12T09:12:44.512+00:00",
    "reset_at": "2026-11-12T09:12:44.512+00:00",
    "models": ["deepseek-v4.1-flash:free", "mimo-v2.6-flash:free"],
    "models_enabled": True,
}


def settings(**overrides):
    base = dict(
        database_url="sqlite:///:memory:",
        tokenharbor_base_url="https://tokenharbor.ai/v1",
        tokenharbor_api_key="thk_live_test",
    )
    base.update(overrides)
    return Settings(**base)


def service_with(handler, **overrides):
    client = httpx.Client(transport=httpx.MockTransport(handler))
    return AllowanceService(settings(**overrides), client=client)


def test_allowance_endpoint_from_base_url():
    assert allowance_endpoint("https://tokenharbor.ai/v1") == "https://tokenharbor.ai/api/cli/free-tier"


def test_parses_allowance_response():
    service = service_with(lambda request: httpx.Response(200, json=SAMPLE))
    info = service.status(force=True)
    assert info.available
    assert info.on_plan
    assert info.used_pct == 12
    assert info.free_models == ["deepseek-v4.1-flash:free", "mimo-v2.6-flash:free"]
    assert info.reset_at is not None


def test_missing_key():
    service = service_with(lambda request: httpx.Response(200, json=SAMPLE), tokenharbor_api_key="")
    info = service.status(force=True)
    assert info.available is False
    assert info.error_kind == "no_key"


def test_invalid_credentials():
    service = service_with(lambda request: httpx.Response(401, json={"error": "unauthorized"}))
    info = service.status(force=True)
    assert info.error_kind == "unauthorized"


def test_email_verification_forbidden():
    service = service_with(lambda request: httpx.Response(403, json={"error": "email_verification_required"}))
    info = service.status(force=True)
    assert info.error_kind == "forbidden"


def test_server_error_without_cache():
    service = service_with(lambda request: httpx.Response(500, json={}))
    info = service.status(force=True)
    assert info.available is False
    assert info.error_kind == "server"


def test_server_error_keeps_last_good(monkeypatch):
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(200, json=SAMPLE)
        return httpx.Response(500, json={})

    service = service_with(handler)
    good = service.status(force=True)
    assert good.available
    # Force refresh interval to bypass through a tiny allowance window.
    service.settings.allowance_refresh_seconds = 0
    kept = service.status(force=True)
    assert kept.available
    assert kept.error and "refresh" in kept.error


def test_cache_returns_same_object():
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        return httpx.Response(200, json=SAMPLE)

    service = service_with(handler)
    service.settings.allowance_refresh_seconds = 60
    service.status(force=True)
    service.status()
    assert calls["n"] == 1


def test_select_model_prefers_deepseek_free():
    model, source = select_deepseek_free_model(["gpt-5.5", "deepseek-v4.1-flash:free", "x:free"])
    assert model == "deepseek-v4.1-flash:free"
    assert source == "allowance"


def test_select_model_configured_override():
    model, source = select_deepseek_free_model(
        ["deepseek-v4.1-flash:free"], configured="deepseek-v4.1-flash:free"
    )
    assert model == "deepseek-v4.1-flash:free"
    assert source == "configured"


def test_select_model_configured_paid_rejected():
    model, source = select_deepseek_free_model(["deepseek-v4.1-flash:free"], configured="gpt-5.5")
    assert model is None
    assert source == "configured_unavailable"


def test_select_model_none():
    model, source = select_deepseek_free_model(["gpt-5.5"])
    assert model is None
    assert source == "none"


def test_select_model_without_free_suffix():
    # The live free-tier endpoint may omit the :free suffix in the models array.
    models = ["deepseek-v4-flash", "mimo-v2.6-flash", "mimo-v2.5", "deepseek-v4.1-flash"]
    model, source = select_deepseek_free_model(models)
    assert model in {"deepseek-v4-flash:free", "deepseek-v4.1-flash:free"}
    assert source == "allowance"


def test_configured_with_suffix_matches_plain_id():
    model, source = select_deepseek_free_model(
        ["deepseek-v4.1-flash"], configured="deepseek-v4.1-flash:free"
    )
    assert model == "deepseek-v4.1-flash:free"
    assert source == "configured"


def test_configured_plain_matches_suffixed_list():
    model, source = select_deepseek_free_model(
        ["deepseek-v4.1-flash:free"], configured="deepseek-v4.1-flash"
    )
    assert model == "deepseek-v4.1-flash:free"
    assert source == "configured"


def test_non_deepseek_free_only_pauses():
    model, source = select_deepseek_free_model(["mimo-v2.6-flash"])
    assert model is None
    assert source == "none"


def test_free_models_property_adds_suffix():
    from judolint.intelligence.tokenharbor import AllowanceInfo

    info = AllowanceInfo(models=["deepseek-v4-flash", "mimo-v2.5"])
    assert info.free_models == ["deepseek-v4-flash:free", "mimo-v2.5:free"]


def test_pause_when_exhausted():
    info = service_with(lambda request: httpx.Response(200, json={**SAMPLE, "exhausted": True})).status(force=True)
    paused, reason = pause_decision(info, "deepseek-v4.1-flash:free", "allowance")
    assert paused
    assert "habis" in reason


def test_pause_when_models_disabled():
    info = service_with(
        lambda request: httpx.Response(200, json={**SAMPLE, "models_enabled": False})
    ).status(force=True)
    paused, reason = pause_decision(info, "deepseek-v4.1-flash:free", "allowance")
    assert paused
    assert "dimatikan" in reason


def test_no_pause_when_free_model_available():
    info = service_with(lambda request: httpx.Response(200, json=SAMPLE)).status(force=True)
    paused, reason = pause_decision(info, "deepseek-v4.1-flash:free", "allowance")
    assert not paused
    assert reason is None


def test_pause_when_no_model():
    info = service_with(lambda request: httpx.Response(200, json={**SAMPLE, "models": ["gpt-5.5"]})).status(force=True)
    paused, reason = pause_decision(info, None, "none")
    assert paused
