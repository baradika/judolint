"""Pydantic schemas for API requests and responses."""

from __future__ import annotations

from datetime import datetime
from typing import Generic, TypeVar

from pydantic import BaseModel, ConfigDict, Field

from .constants import ClassificationLabel, ReviewStatus

T = TypeVar("T")


class ORMModel(BaseModel):
    model_config = ConfigDict(from_attributes=True)


class Page(BaseModel, Generic[T]):
    items: list[T]
    total: int
    limit: int
    offset: int


class HealthResponse(BaseModel):
    status: str
    app_env: str
    version: str
    database: str


class ProviderStatus(BaseModel):
    name: str
    provider_type: str
    enabled: bool
    available: bool
    detail: str | None = None


class SystemStatusResponse(BaseModel):
    app_env: str
    version: str
    database: str
    worker_running: bool
    providers: list[ProviderStatus]
    counts: dict[str, int]


class AIUsageSummary(BaseModel):
    requests_sent: int
    cache_hits: int
    cache_misses: int
    failures: int
    input_tokens: int
    output_tokens: int


class AIStatusResponse(BaseModel):
    configured: bool
    key_present: bool
    base_url: str
    selected_model: str | None
    model_source: str
    allowance_available: bool
    models_enabled: bool
    free_models: list[str]
    exhausted: bool
    used_pct: int | None
    reset_at: datetime | None
    on_plan: bool
    last_checked_at: datetime | None
    last_error: str | None
    paused: bool
    pause_reason: str | None
    usage: AIUsageSummary


class DiscoveryPreviewRequest(BaseModel):
    categories: list[str] = Field(
        default_factory=lambda: ["direct", "slang", "numeric", "transaction", "curated"]
    )
    extra_terms: list[str] = Field(default_factory=list)
    max_queries: int = Field(default=50, ge=1, le=500)


class GeneratedQueryOut(BaseModel):
    text: str
    category: str
    priority: int


class DiscoveryPreviewResponse(BaseModel):
    count: int
    queries: list[GeneratedQueryOut]


class DiscoveryStartRequest(BaseModel):
    providers: list[str] = Field(default_factory=lambda: ["tavily"])
    categories: list[str] = Field(
        default_factory=lambda: ["direct", "slang", "numeric", "transaction", "curated"]
    )
    extra_terms: list[str] = Field(default_factory=list)
    query_limit: int = Field(default=10, ge=1, le=200)
    max_results: int = Field(default=10, ge=1, le=50)
    scrape: bool = True
    analyze: bool = True
    render: bool = True
    max_pages_per_domain: int | None = Field(default=None, ge=1, le=50)
    max_crawl_depth: int | None = Field(default=None, ge=0, le=5)
    process_pending: bool = False
    expand_subdomains: bool = False


class JobActionRequest(BaseModel):
    job_id: str


class JobOut(ORMModel):
    id: str
    kind: str
    state: str
    requested_state: str
    providers: list[str]
    options: dict
    stats: dict
    progress_message: str
    error: str | None
    created_at: datetime
    started_at: datetime | None
    updated_at: datetime
    finished_at: datetime | None


class ClassificationOut(ORMModel):
    id: int
    candidate_id: int
    source: str
    classification: ClassificationLabel
    confidence_score: float
    supporting_evidence: list
    matched_indicators: list
    source_urls: list
    missing_evidence: list
    false_positive_reason: str | None
    requires_human_review: bool
    model: str | None
    prompt_version: str | None
    input_tokens: int | None
    output_tokens: int | None
    is_current: bool
    created_at: datetime


class EvidenceOut(ORMModel):
    id: int
    candidate_id: int
    page_id: int | None
    kind: str
    excerpt: str
    source_url: str | None
    matched_keywords: list
    indicator_categories: list
    screenshot_path: str | None
    content_hash: str | None
    analysis_version: str
    created_at: datetime


class ScrapedPageOut(ORMModel):
    id: int
    candidate_id: int
    url: str
    final_url: str
    http_status: int | None
    content_type: str | None
    title: str | None
    meta_description: str | None
    rendered: bool
    depth: int
    content_hash: str | None
    fetched_at: datetime


class ReviewOut(ORMModel):
    id: int
    candidate_id: int
    decision: str
    reviewer: str
    notes: str | None
    created_at: datetime


class CandidateSourceOut(ORMModel):
    id: int
    provider: str
    query_text: str
    title: str | None
    snippet: str | None


class CandidateListItem(ORMModel):
    id: int
    original_url: str
    normalized_url: str
    host: str
    path: str
    source_count: int
    review_status: ReviewStatus
    latest_classification: ClassificationLabel | None = None
    confidence_score: float | None = None
    first_seen_at: datetime
    updated_at: datetime


class CandidateDetail(CandidateListItem):
    fetch_url: str
    content_hash: str | None
    sources: list[CandidateSourceOut] = Field(default_factory=list)
    classifications: list[ClassificationOut] = Field(default_factory=list)
    evidence: list[EvidenceOut] = Field(default_factory=list)
    pages: list[ScrapedPageOut] = Field(default_factory=list)
    reviews: list[ReviewOut] = Field(default_factory=list)


class ReviewRequest(BaseModel):
    decision: ReviewStatus
    reviewer: str = Field(default="reviewer", max_length=128)
    notes: str | None = None


class AnalyzeRequest(BaseModel):
    force: bool = False


class PackageRequest(BaseModel):
    contact: str | None = None
    cluster: list[str] = Field(default_factory=list)
    tools_used: list[str] | None = None
    ai_used: list[str] | None = None
    category_claim: str = "judol"
    team: str | None = None
    submission_id: str | None = None


class ActionResponse(BaseModel):
    ok: bool
    message: str
    job: JobOut | None = None


class ExportResponse(BaseModel):
    ready_count: int
    files: dict[str, str]
    generated_at: datetime
    history_id: int | None = None
