"""Submission export endpoints."""

from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy import select
from sqlalchemy.orm import Session

from ..config import get_settings
from ..constants import ReviewStatus
from ..export import SubmissionExporter
from ..models import Candidate, ExportHistory
from ..schemas import ExportResponse
from ..submission import generate_submission_package
from .deps import get_session, require_auth

router = APIRouter(prefix="/api/v1/exports", tags=["exports"])


@router.post("/generate", response_model=ExportResponse)
def generate_exports(
    session: Session = Depends(get_session),
    _auth: None = Depends(require_auth),
) -> ExportResponse:
    exporter = SubmissionExporter(session, get_settings())
    result = exporter.generate()
    session.commit()
    return ExportResponse(
        ready_count=result.ready_count,
        files=result.files,
        generated_at=result.generated_at,
        history_id=result.history_id,
    )


@router.get("/submission-ready")
def download_submission_ready(
    fmt: str = "txt",
    session: Session = Depends(get_session),
):
    settings = get_settings()
    exporter = SubmissionExporter(session, settings)
    result = exporter.generate()
    session.commit()

    if fmt not in ("txt", "csv"):
        raise HTTPException(status_code=422, detail="format harus txt atau csv")
    key = "submission_ready_txt" if fmt == "txt" else "submission_ready_csv"
    path = result.files[key]
    if not os.path.isfile(path):
        raise HTTPException(status_code=500, detail="file export tidak terbentuk")
    media_type = "text/plain" if fmt == "txt" else "text/csv"
    filename = os.path.basename(path)
    return FileResponse(path, media_type=media_type, filename=filename)


@router.post("/packages")
def generate_packages(
    session: Session = Depends(get_session),
    _auth: None = Depends(require_auth),
) -> list[dict]:
    approved = list(
        session.execute(
            select(Candidate).where(Candidate.review_status == ReviewStatus.APPROVED)
        ).scalars()
    )
    settings = get_settings()
    return [
        generate_submission_package(session, settings, candidate) for candidate in approved
    ]


@router.get("/history")
def export_history(
    limit: int = 50, session: Session = Depends(get_session)
) -> list[dict]:
    rows = list(
        session.execute(
            select(ExportHistory).order_by(ExportHistory.created_at.desc()).limit(limit)
        ).scalars()
    )
    return [
        {
            "id": row.id,
            "kind": row.kind,
            "path": row.path,
            "count": row.count,
            "created_at": row.created_at,
        }
        for row in rows
    ]
