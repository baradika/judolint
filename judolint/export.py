"""Submission export: approved URLs, CSV listings, and evidence dossiers."""

from __future__ import annotations

import csv
import json
import os
from dataclasses import dataclass, field
from datetime import datetime, timezone
from urllib.parse import urlsplit

from sqlalchemy import select

from . import ANALYSIS_VERSION
from .config import Settings
from .constants import ReviewStatus
from .models import (
    Candidate,
    Classification,
    Evidence,
    ExportHistory,
    HumanReview,
    ScrapedPage,
)
from .normalization import normalize_url, validate_submission_url


@dataclass
class ExportResult:
    ready_count: int
    files: dict[str, str] = field(default_factory=dict)
    generated_at: datetime = field(default_factory=lambda: datetime.now(timezone.utc))
    history_id: int | None = None
    notes: list[str] = field(default_factory=list)


def submission_url_for(candidate: Candidate) -> str | None:
    """Return a competition-valid URL derived from the candidate."""
    try:
        parts = urlsplit(candidate.fetch_url)
    except ValueError:
        return None
    host = parts.hostname or ""
    if not host:
        return None
    path = parts.path or ""
    url = f"{parts.scheme or 'https'}://{host}{path}"
    ok, _reason = validate_submission_url(url)
    return url if ok else None


class SubmissionExporter:
    def __init__(self, session, settings: Settings) -> None:
        self.session = session
        self.settings = settings

    def generate(self) -> ExportResult:
        output_dir = os.path.abspath(self.settings.output_dir)
        os.makedirs(output_dir, exist_ok=True)
        dossier_dir = os.path.join(output_dir, "evidence_dossiers")
        os.makedirs(dossier_dir, exist_ok=True)

        result = ExportResult(ready_count=0)
        approved = list(
            self.session.execute(
                select(Candidate).where(Candidate.review_status == ReviewStatus.APPROVED)
            ).scalars()
        )

        rows: list[dict] = []
        seen_keys: set[str] = set()
        for candidate in approved:
            submission_url = submission_url_for(candidate)
            if submission_url is None:
                result.notes.append(
                    f"kandidat {candidate.id} dilewati: URL tidak valid untuk submission"
                )
                continue
            try:
                key = normalize_url(submission_url).normalized
            except Exception:  # noqa: BLE001
                result.notes.append(f"kandidat {candidate.id} dilewati: normalisasi gagal")
                continue
            classification = self._latest_classification(candidate.id)
            if key in seen_keys:
                rows.append(self._row(candidate, submission_url, classification, "duplicate_local"))
                continue
            seen_keys.add(key)
            rows.append(self._row(candidate, submission_url, classification, "unique"))

        unique_rows = [row for row in rows if row["duplicate_status"] == "unique"]
        result.ready_count = len(unique_rows)

        txt_path = os.path.join(output_dir, "submission_ready.txt")
        with open(txt_path, "w", encoding="utf-8") as handle:
            for row in unique_rows:
                handle.write(row["submission_url"] + "\n")
        result.files["submission_ready_txt"] = txt_path

        csv_path = os.path.join(output_dir, "submission_ready.csv")
        self._write_csv(
            csv_path,
            rows,
            [
                "submission_url",
                "normalized_url",
                "classification",
                "confidence_score",
                "evidence_summary",
                "human_review_status",
                "duplicate_status",
            ],
        )
        result.files["submission_ready_csv"] = csv_path

        classified = self._all_candidates_csv(dossier_dir)
        result.files["classified_candidates_csv"] = classified
        result.files["evidence_dossiers_dir"] = dossier_dir

        self._write_dossiers(dossier_dir, approved)
        notes_path = self._write_notes(output_dir, result)
        result.files["submission_notes_md"] = notes_path

        history = ExportHistory(
            kind="submission_ready",
            path=txt_path,
            count=result.ready_count,
            filters={"analysis_version": ANALYSIS_VERSION},
        )
        self.session.add(history)
        self.session.flush()
        result.history_id = history.id
        return result

    def _latest_classification(self, candidate_id: int) -> Classification | None:
        return self.session.execute(
            select(Classification)
            .where(Classification.candidate_id == candidate_id, Classification.is_current.is_(True))
            .order_by(Classification.created_at.desc())
            .limit(1)
        ).scalar_one_or_none()

    def _row(self, candidate, submission_url, classification, duplicate_status) -> dict:
        try:
            normalized = normalize_url(submission_url).normalized
        except Exception:  # noqa: BLE001
            normalized = candidate.normalized_url
        evidence_summary = ""
        if classification and classification.supporting_evidence:
            evidence_summary = " | ".join(str(item) for item in classification.supporting_evidence[:3])
        return {
            "submission_url": submission_url,
            "normalized_url": normalized,
            "classification": classification.classification if classification else "",
            "confidence_score": f"{classification.confidence_score:.2f}" if classification else "",
            "evidence_summary": evidence_summary.replace("\n", " ")[:500],
            "human_review_status": str(candidate.review_status),
            "duplicate_status": duplicate_status,
        }

    def _write_csv(self, path: str, rows: list[dict], columns: list[str]) -> None:
        with open(path, "w", encoding="utf-8", newline="") as handle:
            writer = csv.DictWriter(handle, fieldnames=columns)
            writer.writeheader()
            for row in rows:
                writer.writerow(row)

    def _all_candidates_csv(self, dossier_dir: str) -> str:
        output_dir = os.path.abspath(self.settings.output_dir)
        path = os.path.join(output_dir, "classified_candidates.csv")
        candidates = list(self.session.execute(select(Candidate)).scalars())
        rows = []
        for candidate in candidates:
            classification = self._latest_classification(candidate.id)
            rows.append(
                {
                    "candidate_id": candidate.id,
                    "original_url": candidate.original_url,
                    "normalized_url": candidate.normalized_url,
                    "host": candidate.host,
                    "classification": classification.classification if classification else "",
                    "confidence_score": (
                        f"{classification.confidence_score:.2f}" if classification else ""
                    ),
                    "source": classification.source if classification else "",
                    "requires_human_review": (
                        str(classification.requires_human_review).lower() if classification else ""
                    ),
                    "review_status": str(candidate.review_status),
                    "source_count": candidate.source_count,
                }
            )
        self._write_csv(
            path,
            rows,
            [
                "candidate_id",
                "original_url",
                "normalized_url",
                "host",
                "classification",
                "confidence_score",
                "source",
                "requires_human_review",
                "review_status",
                "source_count",
            ],
        )
        return path

    def _serialize(self, obj, fields: list[str]) -> dict:
        result = {}
        for name in fields:
            value = getattr(obj, name, None)
            if isinstance(value, datetime):
                value = value.isoformat()
            result[name] = value
        return result

    def _write_dossiers(self, dossier_dir: str, candidates: list[Candidate]) -> None:
        classification_fields = [
            "id",
            "source",
            "classification",
            "confidence_score",
            "supporting_evidence",
            "matched_indicators",
            "source_urls",
            "missing_evidence",
            "false_positive_reason",
            "requires_human_review",
            "model",
            "prompt_version",
            "analysis_version",
            "created_at",
        ]
        evidence_fields = [
            "id",
            "kind",
            "excerpt",
            "source_url",
            "matched_keywords",
            "indicator_categories",
            "screenshot_path",
            "content_hash",
            "created_at",
        ]
        for candidate in candidates:
            classification = self._latest_classification(candidate.id)
            evidence = list(
                self.session.execute(
                    select(Evidence).where(Evidence.candidate_id == candidate.id)
                ).scalars()
            )
            pages = list(
                self.session.execute(
                    select(ScrapedPage).where(ScrapedPage.candidate_id == candidate.id)
                ).scalars()
            )
            reviews = list(
                self.session.execute(
                    select(HumanReview).where(HumanReview.candidate_id == candidate.id)
                ).scalars()
            )
            dossier = {
                "candidate": {
                    "id": candidate.id,
                    "original_url": candidate.original_url,
                    "normalized_url": candidate.normalized_url,
                    "fetch_url": candidate.fetch_url,
                    "host": candidate.host,
                    "review_status": str(candidate.review_status),
                },
                "classification": (
                    self._serialize(classification, classification_fields)
                    if classification
                    else None
                ),
                "evidence": [self._serialize(item, evidence_fields) for item in evidence],
                "pages": [
                    {
                        "url": page.url,
                        "final_url": page.final_url,
                        "http_status": page.http_status,
                        "title": page.title,
                        "rendered": page.rendered,
                        "content_hash": page.content_hash,
                    }
                    for page in pages
                ],
                "reviews": [
                    self._serialize(review, ["id", "decision", "reviewer", "notes", "created_at"])
                    for review in reviews
                ],
                "analysis_version": ANALYSIS_VERSION,
            }
            with open(
                os.path.join(dossier_dir, f"candidate_{candidate.id}.json"), "w", encoding="utf-8"
            ) as handle:
                json.dump(dossier, handle, ensure_ascii=False, indent=2, default=str)

    def _write_notes(self, output_dir: str, result: ExportResult) -> str:
        path = os.path.join(output_dir, "submission_notes.md")
        generated = result.generated_at.strftime("%Y-%m-%d %H:%M:%S UTC")
        lines = [
            "# Catatan Submission",
            "",
            f"Dibuat: {generated}",
            f"Analysis version: {ANALYSIS_VERSION}",
            f"Jumlah URL siap submit: {result.ready_count}",
            "",
            "Export ini hanya berisi kandidat yang sudah disetujui manusia. "
            "URL divalidasi terhadap aturan kompetisi dan duplikat lokal dalam dataset ini dibuang.",
            "Pemeriksaan duplikat global tetap menjadi kewenangan dashboard IMPHNEN.",
            "",
        ]
        if result.notes:
            lines.append("## Catatan")
            lines.extend(f"- {note}" for note in result.notes)
        with open(path, "w", encoding="utf-8") as handle:
            handle.write("\n".join(lines) + "\n")
        return path
