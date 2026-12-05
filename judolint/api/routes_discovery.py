"""Discovery preview and job control endpoints."""

from __future__ import annotations

import uuid

from fastapi import APIRouter, Depends, HTTPException, status
from sqlalchemy.orm import Session

from ..constants import JobState
from ..keywords import QueryGenerationOptions, generate_queries
from ..models import DiscoveryJob
from ..schemas import (
    ActionResponse,
    DiscoveryPreviewRequest,
    DiscoveryPreviewResponse,
    DiscoveryStartRequest,
    GeneratedQueryOut,
    JobActionRequest,
    JobOut,
)
from .deps import get_services, get_session, require_auth

router = APIRouter(prefix="/api/v1/discovery", tags=["discovery"])


@router.post("/preview", response_model=DiscoveryPreviewResponse)
def preview_queries(
    payload: DiscoveryPreviewRequest,
    services=Depends(get_services),
) -> DiscoveryPreviewResponse:
    generated = generate_queries(
        QueryGenerationOptions(
            categories=payload.categories,
            extra_terms=payload.extra_terms,
            max_queries=payload.max_queries,
        )
    )
    return DiscoveryPreviewResponse(
        count=len(generated),
        queries=[GeneratedQueryOut(text=q.text, category=q.category, priority=q.priority) for q in generated],
    )


@router.post("/start", response_model=JobOut, status_code=status.HTTP_201_CREATED)
def start_discovery(
    payload: DiscoveryStartRequest,
    services=Depends(get_services),
    session: Session = Depends(get_session),
    _auth: None = Depends(require_auth),
) -> JobOut:
    known_providers = set(services.providers.keys())
    unknown = [name for name in payload.providers if name not in known_providers]
    if unknown:
        raise HTTPException(status_code=422, detail=f"provider tidak dikenal: {', '.join(unknown)}")

    job = DiscoveryJob(
        id=str(uuid.uuid4()),
        kind="discovery",
        state=JobState.QUEUED,
        requested_state=JobState.RUNNING,
        providers=payload.providers,
        query_ids=[],
        options={
            "categories": payload.categories,
            "extra_terms": payload.extra_terms,
            "query_limit": payload.query_limit,
            "max_results": payload.max_results,
            "scrape": payload.scrape,
            "analyze": payload.analyze,
            "render": payload.render,
            "max_pages_per_domain": payload.max_pages_per_domain,
            "max_crawl_depth": payload.max_crawl_depth,
            "process_pending": payload.process_pending,
            "expand_subdomains": payload.expand_subdomains,
        },
        stats={},
        progress_message="dalam antrean",
    )
    session.add(job)
    session.commit()
    session.refresh(job)
    return JobOut.model_validate(job)


def _get_job(session: Session, job_id: str) -> DiscoveryJob:
    job = session.get(DiscoveryJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job tidak ditemukan")
    return job


@router.post("/pause", response_model=ActionResponse)
def pause_discovery(
    payload: JobActionRequest,
    session: Session = Depends(get_session),
    _auth: None = Depends(require_auth),
) -> ActionResponse:
    job = _get_job(session, payload.job_id)
    if job.state in (JobState.COMPLETED, JobState.FAILED, JobState.CANCELLED):
        raise HTTPException(status_code=409, detail=f"job sudah {job.state}, tidak bisa dijeda")
    job.requested_state = JobState.PAUSED
    if job.state == JobState.QUEUED:
        job.state = JobState.PAUSED
    session.commit()
    session.refresh(job)
    return ActionResponse(ok=True, message="permintaan pause dicatat", job=JobOut.model_validate(job))


@router.post("/resume", response_model=ActionResponse)
def resume_discovery(
    payload: JobActionRequest,
    session: Session = Depends(get_session),
    _auth: None = Depends(require_auth),
) -> ActionResponse:
    job = _get_job(session, payload.job_id)
    if job.state not in (JobState.PAUSED, JobState.INTERRUPTED):
        raise HTTPException(status_code=409, detail=f"job berstatus {job.state}, tidak bisa dilanjutkan")
    job.requested_state = JobState.RUNNING
    job.state = JobState.QUEUED
    job.progress_message = "menunggu dilanjutkan"
    session.commit()
    session.refresh(job)
    return ActionResponse(ok=True, message="job diantrekan kembali", job=JobOut.model_validate(job))


@router.post("/cancel", response_model=ActionResponse)
def cancel_discovery(
    payload: JobActionRequest,
    session: Session = Depends(get_session),
    _auth: None = Depends(require_auth),
) -> ActionResponse:
    from datetime import datetime, timezone

    job = _get_job(session, payload.job_id)
    if job.state in (JobState.COMPLETED, JobState.FAILED, JobState.CANCELLED):
        raise HTTPException(status_code=409, detail=f"job sudah {job.state}")
    job.requested_state = JobState.CANCELLED
    if job.state in (JobState.QUEUED, JobState.PAUSED, JobState.INTERRUPTED):
        job.state = JobState.CANCELLED
        job.finished_at = datetime.now(timezone.utc)
    session.commit()
    session.refresh(job)
    return ActionResponse(ok=True, message="job dibatalkan", job=JobOut.model_validate(job))
