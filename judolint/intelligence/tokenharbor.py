"""Token Harbor allowance monitoring and free model selection."""

from __future__ import annotations

import threading
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urlsplit

import httpx

from ..config import Settings


def _parse_dt(value) -> datetime | None:
    if not value or not isinstance(value, str):
        return None
    text = value.strip()
    if text.endswith("Z"):
        text = text[:-1] + "+00:00"
    try:
        parsed = datetime.fromisoformat(text)
    except ValueError:
        return None
    if parsed.tzinfo is None:
        parsed = parsed.replace(tzinfo=timezone.utc)
    return parsed


class AllowanceError(RuntimeError):
    def __init__(self, kind: str, message: str) -> None:
        super().__init__(message)
        self.kind = kind


def _base_model_id(model_id: str) -> str:
    return model_id[:-5] if model_id.endswith(":free") else model_id


def _free_id(model_id: str) -> str:
    return model_id if model_id.endswith(":free") else f"{model_id}:free"


@dataclass
class AllowanceInfo:
    available: bool = False
    on_plan: bool = False
    plan_name: str | None = None
    plan_used_pct: int = 0
    plan_exhausted: bool = False
    used_pct: int = 0
    exhausted: bool = False
    activated: bool = False
    period_started_at: datetime | None = None
    period_ends_at: datetime | None = None
    reset_at: datetime | None = None
    models: list[str] = field(default_factory=list)
    models_enabled: bool = False
    fetched_at: datetime | None = None
    error: str | None = None
    error_kind: str | None = None

    @property
    def free_models(self) -> list[str]:
        # The free-tier endpoint lists the models the key may call for free.
        # Callable free ids carry a ":free" suffix, which some responses omit.
        return [_free_id(model) for model in self.models if model]


def allowance_endpoint(base_url: str) -> str:
    parts = urlsplit(base_url)
    origin = f"{parts.scheme}://{parts.netloc}" if parts.scheme else base_url.rstrip("/")
    return f"{origin}/api/cli/free-tier"


def select_deepseek_free_model(models: list[str], configured: str = "") -> tuple[str | None, str]:
    """Pick the callable free model id from the current allowance list.

    The free-tier endpoint is authoritative for which models the key may call.
    The callable id carries a ``:free`` suffix; some allowance responses list the
    models without it, so the suffix is added when missing.
    """
    candidates: list[str] = []
    seen: set[str] = set()
    for model in models:
        if not model:
            continue
        candidate = _free_id(model)
        if candidate not in seen:
            seen.add(candidate)
            candidates.append(candidate)

    by_base = {_base_model_id(model): model for model in candidates}

    if configured:
        match = by_base.get(_base_model_id(configured))
        if match is not None:
            return match, "configured"
        return None, "configured_unavailable"

    deepseek = [model for model in candidates if "deepseek" in model.lower()]
    if deepseek:
        preferred = [model for model in deepseek if "flash" in model.lower()]
        return (preferred or deepseek)[0], "allowance"
    # Only DeepSeek is used. Switching to another provider's free model would be
    # a silent provider change, which is not allowed.
    return None, "none"


class AllowanceService:
    """Caches the allowance response and refreshes at a fixed interval."""

    def __init__(self, settings: Settings, client: httpx.Client | None = None) -> None:
        self.settings = settings
        self._owns_client = client is None
        self.client = client or httpx.Client(timeout=15)
        self._lock = threading.Lock()
        self._cached: AllowanceInfo | None = None

    def close(self) -> None:
        if self._owns_client:
            self.client.close()

    def status(self, force: bool = False) -> AllowanceInfo:
        with self._lock:
            now = datetime.now(timezone.utc)
            if (
                not force
                and self._cached is not None
                and self._cached.fetched_at is not None
                and (now - self._cached.fetched_at).total_seconds()
                < self.settings.allowance_refresh_seconds
            ):
                return self._cached
            info = self._fetch()
            self._cached = info
            return info

    def _fetch(self) -> AllowanceInfo:
        if not self.settings.tokenharbor_api_key:
            return AllowanceInfo(available=False, error="TOKENHARBOR_API_KEY belum diset", error_kind="no_key")
        url = allowance_endpoint(self.settings.tokenharbor_base_url)
        headers = {"Authorization": f"Bearer {self.settings.tokenharbor_api_key}"}
        try:
            response = self.client.get(url, headers=headers)
        except httpx.HTTPError as exc:
            return self._keep(AllowanceError("network", str(exc)))

        if response.status_code == 401:
            return AllowanceInfo(
                available=False, error="kredensial Token Harbor ditolak", error_kind="unauthorized"
            )
        if response.status_code == 403:
            return AllowanceInfo(
                available=False,
                error="email belum diverifikasi atau free models dimatikan",
                error_kind="forbidden",
            )
        if response.status_code >= 500:
            return self._keep(AllowanceError("server", f"provider error {response.status_code}"))
        if response.status_code != 200:
            return AllowanceInfo(
                available=False, error=f"allowance {response.status_code}", error_kind="unexpected"
            )
        try:
            data = response.json()
        except ValueError:
            return AllowanceInfo(available=False, error="respons allowance bukan JSON", error_kind="bad_response")

        return AllowanceInfo(
            available=True,
            on_plan=bool(data.get("on_plan", False)),
            plan_name=data.get("plan_name"),
            plan_used_pct=int(data.get("plan_used_pct") or 0),
            plan_exhausted=bool(data.get("plan_exhausted", False)),
            used_pct=int(data.get("used_pct") or 0),
            exhausted=bool(data.get("exhausted", False)),
            activated=bool(data.get("activated", False)),
            period_started_at=_parse_dt(data.get("period_started_at")),
            period_ends_at=_parse_dt(data.get("period_ends_at")),
            reset_at=_parse_dt(data.get("reset_at")),
            models=list(data.get("models") or []),
            models_enabled=bool(data.get("models_enabled", False)),
            fetched_at=datetime.now(timezone.utc),
        )

    def _keep(self, exc: AllowanceError) -> AllowanceInfo:
        # Transient outage: preserve the last good reading when one exists.
        if self._cached is not None and self._cached.available:
            kept = self._cached
            kept.error = f"refresh sementara gagal: {exc}"
            kept.error_kind = exc.kind
            return kept
        return AllowanceInfo(available=False, error=str(exc), error_kind=exc.kind)


def pause_decision(info: AllowanceInfo, selected_model: str | None, selected_source: str) -> tuple[bool, str | None]:
    if not info.available:
        return True, info.error or "allowance tidak dapat diverifikasi"
    if not info.models_enabled:
        return True, "free models dimatikan untuk akun ini"
    if info.exhausted:
        return True, "free allowance habis, menunggu reset"
    if selected_model is None:
        if selected_source == "configured_unavailable":
            return True, "TOKENHARBOR_MODEL yang dikonfigurasi bukan model free yang tersedia"
        return True, "tidak ada model DeepSeek free yang tersedia"
    return False, None
