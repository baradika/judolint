"""Candidate listing, detail, analysis, and human review endpoints."""

from __future__ import annotations

from fastapi import APIRouter, Depends, HTTPException, Query
from fastapi.concurrency import run_in_threadpool
from sqlalchemy import func, select
from sqlalchemy.orm import Session

from ..constants import ClassificationLabel, ReviewStatus
from ..models import Candidate, Classification, Evidence, HumanReview, ScrapedPage
from ..pipeline import analyze_candidate_now
from ..submission import generate_submission_package
from ..config import get_settings
from ..schemas import (
    AnalyzeRequest,
    CandidateDetail,
    CandidateListItem,
    CandidateSourceOut,
    ClassificationOut,
    EvidenceOut,
    Page,
    PackageRequest,
    ReviewOut,
    ReviewRequest,
    ScrapedPageOut,
)
from .deps import get_services, get_session, require_auth

router = APIRouter(prefix="/api/v1/candidates", tags=["candidates"])


def _latest_map(session: Session, candidate_ids: list[int]) -> dict[int, Classification]:
    if not candidate_ids:
        return {}
    rows = list(
        session.execute(
            select(Classification).where(
                Classification.candidate_id.in_(candidate_ids),
                Classification.is_current.is_(True),
            )
        ).scalars()
    )
    return {row.candidate_id: row for row in rows}


def _list_item(candidate: Candidate, classification: Classification | None) -> CandidateListItem:
    return CandidateListItem(
        id=candidate.id,
        original_url=candidate.original_url,
        normalized_url=candidate.normalized_url,
        host=candidate.host,
        path=candidate.path,
        source_count=candidate.source_count,
        review_status=ReviewStatus(candidate.review_status),
        latest_classification=(
            ClassificationLabel(classification.classification) if classification else None
        ),
        confidence_score=classification.confidence_score if classification else None,
        first_seen_at=candidate.first_seen_at,
        updated_at=candidate.updated_at,
    )


@router.get("", response_model=Page[CandidateListItem])
def list_candidates(
    review_status: str | None = None,
    classification: str | None = None,
    host: str | None = None,
    q: str | None = None,
    limit: int = Query(default=50, ge=1, le=200),
    offset: int = Query(default=0, ge=0),
    session: Session = Depends(get_session),
) -> Page[CandidateListItem]:
    stmt = select(Candidate)
    count_stmt = select(func.count(func.distinct(Candidate.id))).select_from(Candidate)

    if review_status:
        stmt = stmt.where(Candidate.review_status == review_status)
        count_stmt = count_stmt.where(Candidate.review_status == review_status)
    if host:
        stmt = stmt.where(Candidate.host == host)
        count_stmt = count_stmt.where(Candidate.host == host)
    if q:
        pattern = f"%{q.lower()}%"
        stmt = stmt.where(func.lower(Candidate.normalized_url).like(pattern))
        count_stmt = count_stmt.where(func.lower(Candidate.normalized_url).like(pattern))
    if classification:
        stmt = stmt.join(
            Classification, Classification.candidate_id == Candidate.id
        ).where(
            Classification.is_current.is_(True),
            Classification.classification == classification,
        )
        count_stmt = count_stmt.join(
            Classification, Classification.candidate_id == Candidate.id
        ).where(
            Classification.is_current.is_(True),
            Classification.classification == classification,
        )

    total = int(session.execute(count_stmt).scalar_one())
    rows = list(
        session.execute(
            stmt.order_by(Candidate.updated_at.desc()).limit(limit).offset(offset)
        ).scalars()
    )
    latest = _latest_map(session, [row.id for row in rows])
    return Page[CandidateListItem](
        items=[_list_item(row, latest.get(row.id)) for row in rows],
        total=total,
        limit=limit,
        offset=offset,
    )


@router.get("/{candidate_id}", response_model=CandidateDetail)
def get_candidate(candidate_id: int, session: Session = Depends(get_session)) -> CandidateDetail:
    candidate = session.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="kandidat tidak ditemukan")

    classifications = list(
        session.execute(
            select(Classification)
            .where(Classification.candidate_id == candidate_id)
            .order_by(Classification.created_at.desc())
        ).scalars()
    )
    latest = next((c for c in classifications if c.is_current), None)
    evidence = list(
        session.execute(select(Evidence).where(Evidence.candidate_id == candidate_id)).scalars()
    )
    pages = list(
        session.execute(select(ScrapedPage).where(ScrapedPage.candidate_id == candidate_id)).scalars()
    )
    reviews = list(
        session.execute(
            select(HumanReview)
            .where(HumanReview.candidate_id == candidate_id)
            .order_by(HumanReview.created_at.desc())
        ).scalars()
    )

    return CandidateDetail(
        id=candidate.id,
        original_url=candidate.original_url,
        normalized_url=candidate.normalized_url,
        fetch_url=candidate.fetch_url,
        host=candidate.host,
        path=candidate.path,
        source_count=candidate.source_count,
        review_status=ReviewStatus(candidate.review_status),
        latest_classification=(
            ClassificationLabel(latest.classification) if latest else None
        ),
        confidence_score=latest.confidence_score if latest else None,
        content_hash=candidate.content_hash,
        first_seen_at=candidate.first_seen_at,
        updated_at=candidate.updated_at,
        sources=[
            CandidateSourceOut.model_validate(source) for source in candidate.sources
        ],
        classifications=[ClassificationOut.model_validate(item) for item in classifications],
        evidence=[EvidenceOut.model_validate(item) for item in evidence],
        pages=[ScrapedPageOut.model_validate(item) for item in pages],
        reviews=[ReviewOut.model_validate(item) for item in reviews],
    )


@router.post("/{candidate_id}/analyze", response_model=ClassificationOut)
async def analyze_candidate(
    candidate_id: int,
    payload: AnalyzeRequest,
    services=Depends(get_services),
    _auth: None = Depends(require_auth),
) -> ClassificationOut:
    from ..db import get_session_factory

    def run_analysis():
        session = get_session_factory()()
        try:
            candidate = session.get(Candidate, candidate_id)
            if candidate is None:
                return None
            classification = analyze_candidate_now(services, session, candidate, payload.force)
            session.commit()
            session.refresh(classification)
            return ClassificationOut.model_validate(classification)
        finally:
            session.close()

    result = await run_in_threadpool(run_analysis)
    if result is None:
        raise HTTPException(status_code=404, detail="kandidat tidak ditemukan")
    return result


@router.post("/{candidate_id}/review", response_model=ReviewOut)
def review_candidate(
    candidate_id: int,
    payload: ReviewRequest,
    session: Session = Depends(get_session),
    _auth: None = Depends(require_auth),
) -> ReviewOut:
    candidate = session.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="kandidat tidak ditemukan")
    review = HumanReview(
        candidate_id=candidate_id,
        decision=payload.decision.value,
        reviewer=payload.reviewer,
        notes=payload.notes,
    )
    session.add(review)
    candidate.review_status = payload.decision.value
    session.commit()
    session.refresh(review)
    return ReviewOut.model_validate(review)


@router.post("/{candidate_id}/package")
def build_package(
    candidate_id: int,
    payload: PackageRequest,
    session: Session = Depends(get_session),
    _auth: None = Depends(require_auth),
) -> dict:
    candidate = session.get(Candidate, candidate_id)
    if candidate is None:
        raise HTTPException(status_code=404, detail="kandidat tidak ditemukan")
    return generate_submission_package(
        session,
        get_settings(),
        candidate,
        contact=payload.contact,
        cluster=payload.cluster,
        tools_used=payload.tools_used,
        ai_used=payload.ai_used,
        category_claim=payload.category_claim,
        team=payload.team,
        submission_id=payload.submission_id,
    )
