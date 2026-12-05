# API_REFERENCE

Ringkasan endpoint dan skema backend JUDOLINT. Untuk contoh pemakaian, lihat
`docs/FRONTEND_INTEGRATION.md`. Swagger interaktif ada di `/docs`.

Base URL: `http://127.0.0.1:8000`
Prefix: `/api/v1`

## Endpoint

| Method | Path | Body atau query | Respons |
|---|---|---|---|
| GET | `/health` | - | HealthResponse |
| GET | `/api/v1/system/status` | - | SystemStatusResponse |
| GET | `/api/v1/ai/status` | - | AIStatusResponse |
| POST | `/api/v1/discovery/preview` | DiscoveryPreviewRequest | DiscoveryPreviewResponse |
| POST | `/api/v1/discovery/start` | DiscoveryStartRequest | Job (201) |
| POST | `/api/v1/discovery/pause` | JobActionRequest | ActionResponse |
| POST | `/api/v1/discovery/resume` | JobActionRequest | ActionResponse |
| POST | `/api/v1/discovery/cancel` | JobActionRequest | ActionResponse |
| GET | `/api/v1/jobs` | state, kind, limit, offset | Page[Job] |
| GET | `/api/v1/jobs/{job_id}` | - | Job |
| POST | `/api/v1/jobs/{job_id}/retry` | - | ActionResponse |
| GET | `/api/v1/candidates` | review_status, classification, host, q, limit, offset | Page[CandidateListItem] |
| GET | `/api/v1/candidates/{id}` | - | CandidateDetail |
| POST | `/api/v1/candidates/{id}/analyze` | AnalyzeRequest | Classification |
| POST | `/api/v1/candidates/{id}/review` | ReviewRequest | Review |
| GET | `/api/v1/evidence/{id}` | - | Evidence |
| GET | `/api/v1/evidence/{id}/screenshot` | - | PNG |
| GET | `/api/v1/urls` | classification, review_status, positive_only, fmt, limit | daftar URL |
| POST | `/api/v1/candidates/{id}/package` | PackageRequest | claims.json + dossier PDF |
| POST | `/api/v1/exports/packages` | - | package untuk semua APPROVED |
| POST | `/api/v1/exports/generate` | - | ExportResponse |
| GET | `/api/v1/exports/submission-ready` | fmt=txt\|csv | File |
| GET | `/api/v1/exports/history` | limit | ExportHistory[] |

Endpoint dengan kolom Body pada metode POST memerlukan header
`Authorization: Bearer <token>` bila `API_AUTH_TOKEN` diisi.

## Skema request

```text
DiscoveryPreviewRequest { categories: string[], extra_terms: string[], max_queries: int = 50 }
DiscoveryStartRequest   { providers: string[] = ["tavily"], categories: string[],
                          extra_terms: string[], query_limit: int = 10, max_results: int = 10,
                          scrape: bool = true, analyze: bool = true, render: bool = true,
                          max_pages_per_domain: int|null, max_crawl_depth: int|null,
                          process_pending: bool = false, expand_subdomains: bool = false }
JobActionRequest        { job_id: string }
ReviewRequest           { decision: "APPROVED"|"REJECTED"|"INSUFFICIENT_EVIDENCE",
                          reviewer: string = "reviewer", notes: string|null }
AnalyzeRequest          { force: bool = false }
PackageRequest          { contact: string|null, cluster: string[], tools_used: string[]|null,
                          ai_used: string[]|null, category_claim: string = "judol",
                          team: string|null, submission_id: string|null }
```

## Skema respons

```text
Page[T]          { items: T[], total: int, limit: int, offset: int }
HealthResponse   { status, app_env, version, database }
ActionResponse   { ok: bool, message: string, job: Job|null }

ProviderStatus   { name, provider_type, enabled: bool, available: bool, detail: string|null }
SystemStatus     { app_env, version, database, worker_running: bool,
                   providers: ProviderStatus[], counts: map<string,int> }

AIUsageSummary   { requests_sent, cache_hits, cache_misses, failures, input_tokens, output_tokens }
AIStatus         { configured, key_present, base_url, selected_model, model_source,
                   allowance_available, models_enabled, free_models, exhausted, used_pct,
                   reset_at, on_plan, last_checked_at, last_error, paused, pause_reason, usage }

Job              { id, kind, state, requested_state, providers, options, stats,
                   progress_message, error, created_at, started_at, updated_at, finished_at }

CandidateListItem { id, original_url, normalized_url, host, path, source_count,
                    review_status, latest_classification, confidence_score,
                    first_seen_at, updated_at }
CandidateDetail   { ...CandidateListItem, fetch_url, content_hash,
                    sources: CandidateSource[], classifications: Classification[],
                    evidence: Evidence[], pages: Page[], reviews: Review[] }
CandidateSource   { id, provider, query_text, title, snippet }

Classification    { id, candidate_id, source, classification, confidence_score,
                    supporting_evidence, matched_indicators, source_urls, missing_evidence,
                    false_positive_reason, requires_human_review, model, prompt_version,
                    input_tokens, output_tokens, is_current, created_at }

Evidence          { id, candidate_id, page_id, kind, excerpt, source_url,
                    matched_keywords, indicator_categories, screenshot_path,
                    content_hash, analysis_version, created_at }

PageDetail        { id, candidate_id, url, final_url, http_status, content_type, title,
                    meta_description, rendered, depth, content_hash, fetched_at }

Review            { id, candidate_id, decision, reviewer, notes, created_at }

ExportResponse    { ready_count, files: map<string,string>, generated_at, history_id }
```

## Nilai enum

```text
state / requested_state : QUEUED RUNNING PAUSED COMPLETED FAILED CANCELLED INTERRUPTED
review_status           : NEEDS_REVIEW APPROVED REJECTED INSUFFICIENT_EVIDENCE
classification          : HIGH_CONFIDENCE_GAMBLING PROBABLE_GAMBLING AFFILIATE_OR_PROMOTION
                          GAMBLING_RELATED_NON_OPERATOR NON_GAMBLING
                          INSUFFICIENT_EVIDENCE UNREACHABLE
classification.source   : rules ai manual
evidence.kind           : text keyword metadata search_result screenshot
```

## Kode error

```text
401 token autentikasi salah atau hilang
404 resource tidak ditemukan
409 aksi tidak valid untuk status saat ini
422 validasi payload gagal
500 kesalahan internal
```
