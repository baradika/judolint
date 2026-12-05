"""Evidence retrieval endpoints."""

from __future__ import annotations

import os

from fastapi import APIRouter, Depends, HTTPException
from fastapi.responses import FileResponse
from sqlalchemy.orm import Session

from ..models import Evidence
from ..schemas import EvidenceOut
from .deps import get_session

router = APIRouter(prefix="/api/v1/evidence", tags=["evidence"])


@router.get("/{evidence_id}", response_model=EvidenceOut)
def get_evidence(evidence_id: int, session: Session = Depends(get_session)) -> EvidenceOut:
    evidence = session.get(Evidence, evidence_id)
    if evidence is None:
        raise HTTPException(status_code=404, detail="evidence tidak ditemukan")
    return EvidenceOut.model_validate(evidence)


@router.get("/{evidence_id}/screenshot")
def get_screenshot(evidence_id: int, session: Session = Depends(get_session)) -> FileResponse:
    evidence = session.get(Evidence, evidence_id)
    if evidence is None or not evidence.screenshot_path:
        raise HTTPException(status_code=404, detail="screenshot tidak tersedia")
    path = os.path.abspath(evidence.screenshot_path)
    if not os.path.isfile(path):
        raise HTTPException(status_code=404, detail="file screenshot tidak ditemukan")
    return FileResponse(path, media_type="image/png")
