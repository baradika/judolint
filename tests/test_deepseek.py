import httpx
import pytest

from judolint.config import Settings
from judolint.intelligence.deepseek import AIRequestError, DeepSeekClient


def settings(**overrides):
    base = dict(
        database_url="sqlite:///:memory:",
        tokenharbor_base_url="https://tokenharbor.ai/v1",
        tokenharbor_api_key="thk_live_test",
        ai_max_retries=1,
        ai_request_timeout=5,
        ai_max_output_tokens=200,
    )
    base.update(overrides)
    return Settings(**base)


def client_with(handler, **overrides):
    http = httpx.Client(transport=httpx.MockTransport(handler))
    return DeepSeekClient(settings(**overrides), client=http)


def test_not_configured():
    client = client_with(lambda request: httpx.Response(200, json={}), tokenharbor_api_key="")
    assert client.is_configured() is False
    with pytest.raises(AIRequestError):
        client.chat("m", "s", "u")


def test_success_parses_content_and_usage():
    def handler(request):
        return httpx.Response(
            200,
            json={
                "model": "deepseek-v4.1-flash:free",
                "choices": [{"message": {"content": '{"classification":"NON_GAMBLING"}'}}],
                "usage": {"prompt_tokens": 100, "completion_tokens": 20},
            },
        )

    response = client_with(handler).chat("deepseek-v4.1-flash:free", "sys", "user")
    assert response.content.startswith('{"classification"')
    assert response.input_tokens == 100
    assert response.output_tokens == 20


def test_rate_limit_retry_then_success(monkeypatch):
    monkeypatch.setattr("judolint.intelligence.deepseek.time.sleep", lambda *_: None)
    calls = {"n": 0}

    def handler(request):
        calls["n"] += 1
        if calls["n"] == 1:
            return httpx.Response(429, headers={"Retry-After": "2"})
        return httpx.Response(
            200, json={"choices": [{"message": {"content": "{}"}}]}
        )

    response = client_with(handler, ai_max_retries=2).chat("m", "s", "u")
    assert calls["n"] == 2
    assert response.content == "{}"


def test_rate_limit_exhausted(monkeypatch):
    monkeypatch.setattr("judolint.intelligence.deepseek.time.sleep", lambda *_: None)

    def handler(request):
        return httpx.Response(429, headers={"Retry-After": "2"})

    with pytest.raises(AIRequestError) as exc:
        client_with(handler, ai_max_retries=1).chat("m", "s", "u")
    assert exc.value.kind == "rate_limited"


def test_auth_error():
    with pytest.raises(AIRequestError) as exc:
        client_with(lambda request: httpx.Response(401)).chat("m", "s", "u")
    assert exc.value.kind == "auth"


def test_server_error_exhausted(monkeypatch):
    monkeypatch.setattr("judolint.intelligence.deepseek.time.sleep", lambda *_: None)
    with pytest.raises(AIRequestError) as exc:
        client_with(lambda request: httpx.Response(503), ai_max_retries=1).chat("m", "s", "u")
    assert exc.value.kind == "server"


def test_timeout_reported(monkeypatch):
    monkeypatch.setattr("judolint.intelligence.deepseek.time.sleep", lambda *_: None)

    def handler(request):
        raise httpx.TimeoutException("slow")

    with pytest.raises(AIRequestError) as exc:
        client_with(handler, ai_max_retries=0).chat("m", "s", "u")
    assert exc.value.kind == "timeout"


def test_bad_response_structure():
    with pytest.raises(AIRequestError) as exc:
        client_with(lambda request: httpx.Response(200, json={"nope": True})).chat("m", "s", "u")
    assert exc.value.kind == "bad_response"
