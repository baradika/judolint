"""Shared status constants stored as strings in the database."""

from __future__ import annotations

from enum import StrEnum


class JobState(StrEnum):
    QUEUED = "QUEUED"
    RUNNING = "RUNNING"
    PAUSED = "PAUSED"
    COMPLETED = "COMPLETED"
    FAILED = "FAILED"
    CANCELLED = "CANCELLED"
    INTERRUPTED = "INTERRUPTED"


class ReviewStatus(StrEnum):
    NEEDS_REVIEW = "NEEDS_REVIEW"
    APPROVED = "APPROVED"
    REJECTED = "REJECTED"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"


class ClassificationLabel(StrEnum):
    HIGH_CONFIDENCE_GAMBLING = "HIGH_CONFIDENCE_GAMBLING"
    PROBABLE_GAMBLING = "PROBABLE_GAMBLING"
    AFFILIATE_OR_PROMOTION = "AFFILIATE_OR_PROMOTION"
    GAMBLING_RELATED_NON_OPERATOR = "GAMBLING_RELATED_NON_OPERATOR"
    NON_GAMBLING = "NON_GAMBLING"
    INSUFFICIENT_EVIDENCE = "INSUFFICIENT_EVIDENCE"
    UNREACHABLE = "UNREACHABLE"


class ClassificationSource(StrEnum):
    RULES = "rules"
    AI = "ai"
    MANUAL = "manual"


class JobKind(StrEnum):
    DISCOVERY = "discovery"


class EvidenceKind(StrEnum):
    TEXT = "text"
    KEYWORD = "keyword"
    METADATA = "metadata"
    SEARCH_RESULT = "search_result"
    SCREENSHOT = "screenshot"


# Labels considered positive for the submission exporter unless a human overrides.
POSITIVE_LABELS = {
    ClassificationLabel.HIGH_CONFIDENCE_GAMBLING,
    ClassificationLabel.PROBABLE_GAMBLING,
    ClassificationLabel.AFFILIATE_OR_PROMOTION,
}
