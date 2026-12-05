"""Health, system status, and AI status endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Request
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from .. import __version__
from ..config import get_settings
from ..constants import JobState, ReviewStatus
from ..intelligence.tokenharbor import pause_decision, select_deepseek_free_model
from ..models import AIUsage, Candidate, Classification, DiscoveryJob, Evidence
from ..schemas import (
    AIStatusResponse,
    AIUsageSummary,
    HealthResponse,
    ProviderStatus,
    SystemStatusResponse,
)
from ..scraping.obscura import obscura_status
from .deps import get_services, get_session

health_router = APIRouter()
system_router = APIRouter(prefix="/api/v1", tags=["system"])


@health_router.get("/health", response_model=HealthResponse)
def health() -> HealthResponse:
    settings = get_settings()
    database = "sqlite" if settings.database_url.startswith("sqlite") else "external"
    return HealthResponse(
        status="ok", app_env=settings.app_env, version=__version__, database=database
    )


@system_router.get("/system/status", response_model=SystemStatusResponse)
def system_status(request: Request, session: Session = Depends(get_session)) -> SystemStatusResponse:
    settings = get_settings()
    services = get_services(request)
    worker = request.app.state.worker

    providers = []
    for name, provider_type, available, reason in services.discovery.provider_status():
        providers.append(
            ProviderStatus(
                name=name,
                provider_type=provider_type,
                enabled=available,
                available=available,
                detail=reason,
            )
        )
    render_available, render_reason = obscura_status(settings)
    providers.append(
        ProviderStatus(
            name="obscura",
            provider_type="renderer",
            enabled=settings.render_enabled,
            available=render_available,
            detail=render_reason,
        )
    )

    def count(model, *conditions) -> int:
        stmt = select(func.count()).select_from(model)
        for condition in conditions:
            stmt = stmt.where(condition)
        return int(session.execute(stmt).scalar_one())

    counts = {
        "candidates": count(Candidate),
        "candidates_needs_review": count(
            Candidate, Candidate.review_status == ReviewStatus.NEEDS_REVIEW
        ),
        "candidates_approved": count(
            Candidate, Candidate.review_status == ReviewStatus.APPROVED
        ),
        "candidates_rejected": count(
            Candidate, Candidate.review_status == ReviewStatus.REJECTED
        ),
        "classifications": count(Classification),
        "evidence": count(Evidence),
        "jobs": count(DiscoveryJob),
        "jobs_running": count(DiscoveryJob, DiscoveryJob.state == JobState.RUNNING),
        "jobs_queued": count(DiscoveryJob, DiscoveryJob.state == JobState.QUEUED),
    }

    return SystemStatusResponse(
        app_env=settings.app_env,
        version=__version__,
        database="sqlite" if settings.database_url.startswith("sqlite") else "external",
        worker_running=worker.running,
        providers=providers,
        counts=counts,
    )


@system_router.get("/ai/status", response_model=AIStatusResponse)
def ai_status(request: Request, session: Session = Depends(get_session)) -> AIStatusResponse:
    settings = get_settings()
    services = get_services(request)

    key_present = bool(settings.tokenharbor_api_key)
    info = None
    if not key_present:
        model, source, paused, reason = None, "none", True, "Kunci API AI belum diset"
    elif not settings.ai_allowance_check:
        model = settings.tokenharbor_model or None
        source = "configured"
        paused = model is None
        reason = None if model else "Model AI belum diset"
    else:
        info = services.allowance.status()
        model, source = select_deepseek_free_model(info.models, settings.tokenharbor_model)
        paused, reason = pause_decision(info, model, source)

    usage_rows = session.execute(
        select(AIUsage.cache_hit, AIUsage.success, AIUsage.input_tokens, AIUsage.output_tokens)
    ).all()
    total_requests = len(usage_rows)
    cache_hits = sum(1 for row in usage_rows if row[0])
    successes = sum(1 for row in usage_rows if row[1])
    input_tokens = sum(row[2] or 0 for row in usage_rows)
    output_tokens = sum(row[3] or 0 for row in usage_rows)
    summary = AIUsageSummary(
        requests_sent=total_requests,
        cache_hits=cache_hits,
        cache_misses=total_requests - cache_hits,
        failures=total_requests - successes,
        input_tokens=input_tokens,
        output_tokens=output_tokens,
    )

    return AIStatusResponse(
        configured=key_present,
        key_present=key_present,
        base_url=settings.tokenharbor_base_url,
        selected_model=model,
        model_source=source,
        allowance_available=info.available if info else False,
        models_enabled=info.models_enabled if info else True,
        free_models=info.free_models if info else ([model] if model else []),
        exhausted=info.exhausted if info else False,
        used_pct=info.used_pct if info and info.available else None,
        reset_at=info.reset_at if info else None,
        on_plan=info.on_plan if info else False,
        last_checked_at=info.fetched_at if info else None,
        last_error=info.error if info else None,
        paused=paused,
        pause_reason=reason,
        usage=summary,
    )
