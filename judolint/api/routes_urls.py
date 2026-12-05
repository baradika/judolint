"""Flat URL listing endpoint."""

from __future__ import annotations

from fastapi import APIRouter, Depends, Query
from fastapi.responses import PlainTextResponse
from sqlalchemy import and_, select
from sqlalchemy.orm import Session

from ..constants import POSITIVE_LABELS
from ..models import Candidate, Classification
from .deps import get_session

router = APIRouter(prefix="/api/v1", tags=["urls"])


@router.get("/urls")
def list_urls(
    classification: str | None = None,
    review_status: str | None = None,
    positive_only: bool = False,
    fmt: str = Query(default="json", pattern="^(json|txt)$"),
    limit: int = Query(default=5000, ge=1, le=50000),
    session: Session = Depends(get_session),
):
    stmt = select(Candidate, Classification).outerjoin(
        Classification,
        and_(
            Classification.candidate_id == Candidate.id,
            Classification.is_current.is_(True),
        ),
    )
    if classification:
        stmt = stmt.where(Classification.classification == classification)
    if positive_only:
        stmt = stmt.where(Classification.classification.in_([str(label) for label in POSITIVE_LABELS]))
    if review_status:
        stmt = stmt.where(Candidate.review_status == review_status)
    stmt = stmt.order_by(Candidate.id).limit(limit)

    rows = session.execute(stmt).all()
    items = [
        {
            "url": candidate.original_url,
            "normalized_url": candidate.normalized_url,
            "classification": classification_row.classification if classification_row else None,
            "confidence_score": classification_row.confidence_score if classification_row else None,
            "review_status": str(candidate.review_status),
        }
        for candidate, classification_row in rows
    ]
    if fmt == "txt":
        return PlainTextResponse("\n".join(item["url"] for item in items))
    return {"count": len(items), "limit": limit, "urls": items}
