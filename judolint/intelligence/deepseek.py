"""DeepSeek chat-completions client for Token Harbor (OpenAI-compatible)."""

from __future__ import annotations

import time
from dataclasses import dataclass

import httpx

from ..config import Settings


@dataclass
class AIResponse:
    content: str
    model: str
    input_tokens: int | None
    output_tokens: int | None
    latency_ms: int


class AIRequestError(RuntimeError):
    def __init__(self, kind: str, message: str, retry_after: float | None = None) -> None:
        super().__init__(message)
        self.kind = kind
        self.retry_after = retry_after


class DeepSeekClient:
    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self._owns_client = client is None
        self.client = client or httpx.Client(timeout=settings.ai_request_timeout)

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def is_configured(self) -> bool:
        return bool(self.settings.tokenharbor_api_key)

    def chat(
        self,
        model: str,
        system_prompt: str,
        user_prompt: str,
        max_tokens: int | None = None,
    ) -> AIResponse:
        if not self.is_configured():
            raise AIRequestError("auth", "TOKENHARBOR_API_KEY belum diset")

        endpoint = f"{self.settings.tokenharbor_base_url.rstrip('/')}/chat/completions"
        headers = {
            "Authorization": f"Bearer {self.settings.tokenharbor_api_key}",
            "Content-Type": "application/json",
        }
        payload = {
            "model": model,
            "messages": [
                {"role": "system", "content": system_prompt},
                {"role": "user", "content": user_prompt},
            ],
            "max_tokens": max_tokens or self.settings.ai_max_output_tokens,
            "temperature": 0,
            "stream": False,
        }

        last_error: AIRequestError | None = None
        for attempt in range(self.settings.ai_max_retries + 1):
            started = time.monotonic()
            try:
                response = self.client.post(endpoint, json=payload, headers=headers)
            except httpx.TimeoutException as exc:
                last_error = AIRequestError("timeout", f"timeout: {exc}")
                if attempt >= self.settings.ai_max_retries:
                    raise last_error
                time.sleep(2**attempt)
                continue
            except httpx.HTTPError as exc:
                last_error = AIRequestError("network", f"kesalahan jaringan: {exc}")
                if attempt >= self.settings.ai_max_retries:
                    raise last_error
                time.sleep(2**attempt)
                continue

            latency_ms = int((time.monotonic() - started) * 1000)

            if response.status_code == 429:
                retry_after = response.headers.get("Retry-After")
                delay = float(retry_after) if retry_after and retry_after.isdigit() else float(2**attempt)
                last_error = AIRequestError("rate_limited", "HTTP 429", retry_after=delay)
                if attempt >= self.settings.ai_max_retries:
                    raise last_error
                time.sleep(delay)
                continue

            if response.status_code in (401, 403):
                raise AIRequestError("auth", f"kredensial ditolak ({response.status_code})")

            if response.status_code == 402:
                raise AIRequestError(
                    "payment_required",
                    "model tidak dapat dipanggil pada free tier (402)",
                )

            if response.status_code >= 500:
                last_error = AIRequestError("server", f"provider error {response.status_code}")
                if attempt >= self.settings.ai_max_retries:
                    raise last_error
                time.sleep(2**attempt)
                continue

            if response.status_code >= 400:
                raise AIRequestError("bad_request", f"permintaan ditolak ({response.status_code})")

            try:
                data = response.json()
            except ValueError as exc:
                raise AIRequestError("bad_response", "respons bukan JSON") from exc

            try:
                content = data["choices"][0]["message"]["content"]
            except (KeyError, IndexError, TypeError) as exc:
                raise AIRequestError("bad_response", "struktur respons tidak dikenali") from exc

            usage = data.get("usage") or {}
            return AIResponse(
                content=content or "",
                model=data.get("model", model),
                input_tokens=usage.get("prompt_tokens"),
                output_tokens=usage.get("completion_tokens"),
                latency_ms=latency_ms,
            )

        raise last_error or AIRequestError("unknown", "permintaan AI gagal")
