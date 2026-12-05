"""Job listing, detail, and retry endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..constants import JobState
from ..models import DiscoveryJob
from ..schemas import ActionResponse, JobOut, Page
from .deps import get_session, require_auth

router = APIRouter(prefix="/api/v1/jobs", tags=["jobs"])


@router.get("", response_model=Page[JobOut])
def list_jobs(
    state: str | None = None,
    kind: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> Page[JobOut]:
    stmt = select(DiscoveryJob)
    count_stmt = select(func.count()).select_from(DiscoveryJob)
    if state:
        stmt = stmt.where(DiscoveryJob.state == state)
        count_stmt = count_stmt.where(DiscoveryJob.state == state)
    if kind:
        stmt = stmt.where(DiscoveryJob.kind == kind)
        count_stmt = count_stmt.where(DiscoveryJob.kind == kind)
    total = int(session.execute(count_stmt).scalar_one())
    rows = list(
        session.execute(
            stmt.order_by(DiscoveryJob.created_at.desc()).limit(limit).offset(offset)
        ).scalars()
    )
    return Page[JobOut](
        items=[JobOut.model_validate(row) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{job_id}", response_model=JobOut)
def get_job(job_id: str, session: Session = Depends(get_session)) -> JobOut:
    job = session.get(DiscoveryJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job tidak ditemukan")
    return JobOut.model_validate(job)


@router.post("/{job_id}/retry", response_model=ActionResponse)
def retry_job(
    job_id: str,
    session: Session = Depends(get_session),
    _auth: None = Depends(require_auth),
) -> ActionResponse:
    job = session.get(DiscoveryJob, job_id)
    if job is None:
        raise HTTPException(status_code=404, detail="job tidak ditemukan")
    if job.state not in (JobState.FAILED, JobState.INTERRUPTED, JobState.CANCELLED):
        raise HTTPException(status_code=409, detail=f"job berstatus {job.state}, tidak bisa diulang")
    job.state = JobState.QUEUED
    job.requested_state = JobState.RUNNING
    job.error = None
    job.finished_at = None
    job.progress_message = "diantrekan ulang"
    session.commit()
    session.refresh(job)
    return ActionResponse(ok=True, message="job diantrekan ulang", job=JobOut.model_validate(job))
