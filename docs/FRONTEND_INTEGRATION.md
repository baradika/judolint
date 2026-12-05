# FRONTEND_INTEGRATION

Panduan integrasi frontend dengan backend JUDOLINT. Dokumen ini ditulis agar
frontend bisa jalan tanpa membaca kode backend.

Untuk panduan kerja dan saran pembangunan UI, lihat `docs/FRONTEND_GUIDE.md`.

## Koneksi

- Base URL development: `http://127.0.0.1:8000`
- Prefix API: `/api/v1`
- Swagger UI: `http://127.0.0.1:8000/docs`
- OpenAPI JSON: `http://127.0.0.1:8000/openapi.json`
- Health check: `GET /health` (di luar prefix)

CORS diatur lewat variabel `CORS_ORIGINS`. Default `*`. Bila backend memakai
`API_AUTH_TOKEN`, semua endpoint yang mengubah data memerlukan header
`Authorization: Bearer <token>`. Endpoint baca tidak memerlukan token.

Frontend hanya perlu memanggil REST API. Jangan akses SQLite, kredensial
provider, atau kredensial Token Harbor.

## Konvensi umum

- Semua respons JSON memakai `snake_case`.
- Waktu memakai format ISO 8601.
- Daftar memakai paginasi `{ "items": [], "total": 0, "limit": 50, "offset": 0 }`.
- Error memakai bentuk `{ "detail": "pesan" }` dengan status HTTP yang sesuai:
  - `401` token salah atau hilang saat auth aktif
  - `404` resource tidak ditemukan
  - `409` aksi tidak valid untuk status saat ini
  - `422` validasi payload gagal
  - `500` kesalahan internal

## Endpoint

| Method | Path | Fungsi | Auth |
|---|---|---|---|
| GET | `/health` | Health check | tidak |
| GET | `/api/v1/system/status` | Status aplikasi dan provider | tidak |
| GET | `/api/v1/ai/status` | Status AI dan allowance | tidak |
| POST | `/api/v1/discovery/preview` | Preview query yang dihasilkan | tidak |
| POST | `/api/v1/discovery/start` | Mulai discovery | ya |
| POST | `/api/v1/discovery/pause` | Jeda job | ya |
| POST | `/api/v1/discovery/resume` | Lanjutkan job | ya |
| POST | `/api/v1/discovery/cancel` | Batalkan job | ya |
| GET | `/api/v1/jobs` | Daftar job | tidak |
| GET | `/api/v1/jobs/{job_id}` | Detail job | tidak |
| POST | `/api/v1/jobs/{job_id}/retry` | Ulangi job gagal | ya |
| GET | `/api/v1/candidates` | Daftar kandidat | tidak |
| GET | `/api/v1/candidates/{id}` | Detail kandidat | tidak |
| POST | `/api/v1/candidates/{id}/analyze` | Minta analisis | ya |
| POST | `/api/v1/candidates/{id}/review` | Approve atau reject | ya |
| GET | `/api/v1/evidence/{id}` | Detail evidence | tidak |
| GET | `/api/v1/evidence/{id}/screenshot` | File screenshot | tidak |
| GET | `/api/v1/urls` | Semua URL kandidat, filter opsional | tidak |
| POST | `/api/v1/candidates/{id}/package` | Buat claims.json + dossier PDF | ya |
| POST | `/api/v1/exports/packages` | Buat package untuk semua APPROVED | ya |
| POST | `/api/v1/exports/generate` | Buat ulang export | ya |
| GET | `/api/v1/exports/submission-ready` | Unduh daftar siap submit | tidak |
| GET | `/api/v1/exports/history` | Riwayat export | tidak |

## Endpoint: detail

### GET /health

Respons `200`:

```json
{ "status": "ok", "app_env": "development", "version": "0.1.0", "database": "sqlite" }
```

### GET /api/v1/system/status

Respons `200`:

```json
{
  "app_env": "development",
  "version": "0.1.0",
  "database": "sqlite",
  "worker_running": true,
  "providers": [
    { "name": "tavily", "provider_type": "search_api", "enabled": false, "available": false, "detail": "TAVILY_API_KEY belum diset" },
    { "name": "searxng", "provider_type": "metasearch", "enabled": false, "available": false, "detail": "SEARXNG_BASE_URL belum diset" },
    { "name": "obscura", "provider_type": "renderer", "enabled": true, "available": false, "detail": "CDP tidak terjangkau di ws://127.0.0.1:9222" }
  ],
  "counts": {
    "candidates": 2, "candidates_needs_review": 1, "candidates_approved": 1,
    "candidates_rejected": 0, "classifications": 2, "evidence": 2,
    "jobs": 1, "jobs_running": 0, "jobs_queued": 0
  }
}
```

### GET /api/v1/ai/status

Respons `200`:

```json
{
  "configured": false,
  "key_present": false,
  "base_url": "https://tokenharbor.ai/v1",
  "selected_model": null,
  "model_source": "none",
  "allowance_available": false,
  "models_enabled": false,
  "free_models": [],
  "exhausted": false,
  "used_pct": null,
  "reset_at": null,
  "on_plan": false,
  "last_checked_at": null,
  "last_error": "TOKENHARBOR_API_KEY belum diset",
  "paused": true,
  "pause_reason": "TOKENHARBOR_API_KEY belum diset",
  "usage": { "requests_sent": 0, "cache_hits": 0, "cache_misses": 0, "failures": 0, "input_tokens": 0, "output_tokens": 0 }
}
```

Gunakan `paused` dan `pause_reason` untuk menampilkan status AI. Jangan pernah
menampilkan kredensial.

### POST /api/v1/discovery/preview

Request:

```json
{ "categories": ["direct", "numeric"], "extra_terms": [], "max_queries": 50 }
```

Respons `200`:

```json
{ "count": 5, "queries": [ { "text": "\"judi online\"", "category": "direct", "priority": 10 } ] }
```

### POST /api/v1/discovery/start

Request:

```json
{
  "providers": ["tavily"],
  "categories": ["direct", "slang", "numeric", "transaction", "curated"],
  "extra_terms": [],
  "query_limit": 10,
  "max_results": 10,
  "scrape": true,
  "analyze": true,
  "render": true,
  "max_pages_per_domain": 5,
  "max_crawl_depth": 1
}
```

Semua field opsional. `max_pages_per_domain` dan `max_crawl_depth` boleh `null`
untuk memakai default server.

Respons `201`: objek Job.

Error `422` bila provider tidak dikenal.

### POST /api/v1/discovery/pause, resume, cancel

Request: `{ "job_id": "<uuid>" }`.

Respons `200`:

```json
{ "ok": true, "message": "permintaan pause dicatat", "job": { } }
```

Error `404` job tidak ditemukan, `409` aksi tidak valid untuk status saat ini.

### POST /api/v1/jobs/{job_id}/retry

Tanpa body. Respons `200` dengan objek Job. Error `409` bila status bukan
`FAILED`, `INTERRUPTED`, atau `CANCELLED`.

### GET /api/v1/jobs

Query: `state`, `kind`, `limit` (1..200, default 50), `offset` (default 0).

Respons `200`: halaman berisi `Job`.

### GET /api/v1/candidates

Query: `review_status`, `classification`, `host`, `q`, `limit`, `offset`.

Respons `200`: halaman berisi `CandidateListItem`.

### GET /api/v1/candidates/{id}

Respons `200`: `CandidateDetail`.

### POST /api/v1/candidates/{id}/analyze

Request: `{ "force": false }`. Respons `200`: objek `Classification`.

### POST /api/v1/candidates/{id}/review

Request:

```json
{ "decision": "APPROVED", "reviewer": "nama", "notes": "catatan" }
```

`decision` salah satu dari `APPROVED`, `REJECTED`, `INSUFFICIENT_EVIDENCE`.

Respons `200`: objek `Review`. Error `404` bila kandidat tidak ada.

### GET /api/v1/urls

Daftar semua URL kandidat tanpa paginasi, untuk tombol "lihat semua link" atau unduh.

Query: `classification`, `review_status`, `positive_only` (bool), `fmt` (`json` default atau `txt`), `limit` (default 5000).

Respons `json`:

```json
{
  "count": 2,
  "limit": 5000,
  "urls": [
    { "url": "https://contoh-positif.test/", "normalized_url": "contoh-positif.test", "classification": "HIGH_CONFIDENCE_GAMBLING", "confidence_score": 0.75, "review_status": "APPROVED" }
  ]
}
```

Dengan `fmt=txt`, respons berupa teks polos, satu URL per baris.

### POST /api/v1/candidates/{id}/package

Buat paket submission (claims.json + dossier PDF) untuk satu kandidat.

Request (semua opsional): `{ "contact": "...", "team": "...", "category_claim": "judol", "cluster": [], "tools_used": [], "ai_used": [] }`.

Respons `200`:

```json
{ "seed_domain": "contoh-positif.test", "claims_path": "...", "pdf_path": "...", "claim_count": 4, "page_count": 4, "classification": "HIGH_CONFIDENCE_GAMBLING", "analysis_version": "2026.12.1" }
```

### POST /api/v1/exports/packages

Buat paket untuk semua kandidat berstatus `APPROVED`. Respons: array objek seperti di atas.

### GET /api/v1/exports/submission-ready

Query: `fmt` bernilai `txt` (default) atau `csv`. Respons berupa file.

## Data contracts

### Job

```json
{
  "id": "uuid",
  "kind": "discovery",
  "state": "QUEUED",
  "requested_state": "RUNNING",
  "providers": ["tavily"],
  "options": { },
  "stats": {
    "search_queries": 0, "discovered_results": 0, "unique_candidates": 0,
    "scraped_pages": 0, "failed_urls": 0, "ai_classifications": 0,
    "cached_classifications": 0, "rule_classifications": 0,
    "subdomains_found": 0, "subdomains_added": 0, "approved_candidates": 0,
    "provider_errors": [ { "provider": "all", "error": "tidak ada provider yang tersedia" } ]
  },
  "progress_message": "menjalankan discovery",
  "error": null,
  "created_at": "2026-12-04T10:52:16Z",
  "started_at": "2026-12-04T10:52:16Z",
  "updated_at": "2026-12-04T10:52:16Z",
  "finished_at": "2026-12-04T10:52:16Z"
}
```

`state` dan `requested_state` memakai nilai: `QUEUED`, `RUNNING`, `PAUSED`,
`COMPLETED`, `FAILED`, `CANCELLED`, `INTERRUPTED`.

### Candidate list item

```json
{
  "id": 1,
  "original_url": "https://contoh-positif.test/",
  "normalized_url": "contoh-positif.test",
  "host": "contoh-positif.test",
  "path": "/",
  "source_count": 1,
  "review_status": "NEEDS_REVIEW",
  "latest_classification": "HIGH_CONFIDENCE_GAMBLING",
  "confidence_score": 0.75,
  "first_seen_at": "2026-12-04T16:57:30Z",
  "updated_at": "2026-12-04T16:57:30Z"
}
```

`review_status`: `NEEDS_REVIEW`, `APPROVED`, `REJECTED`, `INSUFFICIENT_EVIDENCE`.

`latest_classification`: `HIGH_CONFIDENCE_GAMBLING`, `PROBABLE_GAMBLING`,
`AFFILIATE_OR_PROMOTION`, `GAMBLING_RELATED_NON_OPERATOR`, `NON_GAMBLING`,
`INSUFFICIENT_EVIDENCE`, `UNREACHABLE`, atau `null`.

### Candidate detail

Objek di atas ditambah:

```json
{
  "fetch_url": "https://contoh-positif.test/",
  "content_hash": "abc123",
  "sources": [ { "id": 1, "provider": "tavily", "query_text": "\"judi online\"", "title": "judul", "snippet": "cuplikan" } ],
  "classifications": [ ],
  "evidence": [ ],
  "pages": [ ],
  "reviews": [ ]
}
```

### Classification

```json
{
  "id": 1,
  "candidate_id": 1,
  "source": "rules",
  "classification": "HIGH_CONFIDENCE_GAMBLING",
  "confidence_score": 0.75,
  "supporting_evidence": ["Situs judi online dengan deposit QRIS"],
  "matched_indicators": ["judi online", "deposit qris"],
  "source_urls": ["https://contoh-positif.test/"],
  "missing_evidence": [],
  "false_positive_reason": null,
  "requires_human_review": true,
  "model": null,
  "prompt_version": null,
  "input_tokens": null,
  "output_tokens": null,
  "is_current": true,
  "created_at": "2026-12-04T16:57:30Z"
}
```

`source`: `rules`, `ai`, atau `manual`. `requires_human_review` selalu `true`.

### Evidence

```json
{
  "id": 1,
  "candidate_id": 1,
  "page_id": 1,
  "kind": "keyword",
  "excerpt": "Situs judi online dengan deposit QRIS",
  "source_url": "https://contoh-positif.test/",
  "matched_keywords": ["judi online"],
  "indicator_categories": ["direct", "monetary"],
  "screenshot_path": null,
  "content_hash": "synthetic",
  "analysis_version": "2026.12.1",
  "created_at": "2026-12-04T16:57:30Z"
}
```

`kind`: `text`, `keyword`, `metadata`, `search_result`, `screenshot`.

### Page

```json
{
  "id": 1,
  "candidate_id": 1,
  "url": "https://contoh-positif.test/",
  "final_url": "https://contoh-positif.test/",
  "http_status": 200,
  "content_type": "text/html",
  "title": "Contoh Positif",
  "meta_description": null,
  "rendered": false,
  "depth": 0,
  "content_hash": "synthetic",
  "fetched_at": "2026-12-04T16:57:30Z"
}
```

### Review

```json
{ "id": 1, "candidate_id": 1, "decision": "APPROVED", "reviewer": "saya", "notes": "bukti cukup", "created_at": "2026-12-04T16:57:44Z" }
```

### Export

```json
{
  "ready_count": 1,
  "files": {
    "submission_ready_txt": "/abs/path/output/submission_ready.txt",
    "submission_ready_csv": "/abs/path/output/submission_ready.csv",
    "classified_candidates_csv": "/abs/path/output/classified_candidates.csv",
    "evidence_dossiers_dir": "/abs/path/output/evidence_dossiers",
    "submission_notes_md": "/abs/path/output/submission_notes.md"
  },
  "generated_at": "2026-12-04T16:57:44Z",
  "history_id": 2
}
```

## Siklus hidup job

Status dan transisinya:

- `QUEUED` saat dibuat. Worker mengambil job, lalu menjadi `RUNNING`.
- `PAUSED` bila user menjeda. Dari `QUEUED` langsung `PAUSED`. Dari `RUNNING`
  jeda diterapkan pada batas aman berikutnya.
- `resume` mengubah `PAUSED` atau `INTERRUPTED` kembali ke `QUEUED`, lalu
  `RUNNING`.
- `CANCELLED` bila dibatalkan. Dari `QUEUED`, `PAUSED`, `INTERRUPTED` langsung.
  Dari `RUNNING` pada batas aman berikutnya.
- `COMPLETED` saat selesai normal.
- `FAILED` bila ada error tak terduga. Pesan ada di field `error`.
- `INTERRUPTED` bila aplikasi berhenti saat job berjalan. Saat restart dan
  `RECOVER_INTERRUPTED_JOBS=true`, job dikembalikan ke `QUEUED`.

Status akhir: `COMPLETED`, `FAILED`, `CANCELLED`.

Gunakan polling `GET /api/v1/jobs/{job_id}` setiap 1 sampai 2 detik. WebSocket
belum diperlukan.

## Contoh integrasi TypeScript

```ts
const API_BASE = "http://127.0.0.1:8000";
const AUTH_TOKEN = ""; // isi bila backend memakai API_AUTH_TOKEN

function headers(json = false): HeadersInit {
  const h: Record<string, string> = {};
  if (json) h["Content-Type"] = "application/json";
  if (AUTH_TOKEN) h["Authorization"] = `Bearer ${AUTH_TOKEN}`;
  return h;
}

async function api<T>(path: string, init?: RequestInit): Promise<T> {
  const res = await fetch(`${API_BASE}${path}`, init);
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }
  const type = res.headers.get("content-type") ?? "";
  return (type.includes("application/json") ? res.json() : (res.text() as unknown)) as T;
}
```

Penggunaan untuk kebutuhan utama:

```ts
// 1. Cek kesehatan backend
await api("/health");

// 2. Cek allowance AI
const ai = await api("/api/v1/ai/status");

// 3. Mulai discovery
const job = await api("/api/v1/discovery/start", {
  method: "POST",
  headers: headers(true),
  body: JSON.stringify({ providers: ["tavily"], query_limit: 10, scrape: true, analyze: true }),
});

// 4. Poll status job
async function pollJob(id: string) {
  while (true) {
    const j: any = await api(`/api/v1/jobs/${id}`);
    if (["COMPLETED", "FAILED", "CANCELLED"].includes(j.state)) return j;
    await new Promise((r) => setTimeout(r, 1500));
  }
}
await pollJob(job.id);

// 5. Daftar kandidat (dengan filter)
const list: any = await api(
  "/api/v1/candidates?review_status=NEEDS_REVIEW&limit=20&offset=0"
);

// 6. Detail kandidat
const detail: any = await api(`/api/v1/candidates/${list.items[0].id}`);

// 7. Ambil evidence
const evidence: any = await api(`/api/v1/evidence/${detail.evidence[0].id}`);

// 8. Setujui kandidat
await api(`/api/v1/candidates/${detail.id}/review`, {
  method: "POST",
  headers: headers(true),
  body: JSON.stringify({ decision: "APPROVED", reviewer: "frontend", notes: "bukti cukup" }),
});

// 9. Tolak kandidat
await api(`/api/v1/candidates/${detail.id}/review`, {
  method: "POST",
  headers: headers(true),
  body: JSON.stringify({ decision: "REJECTED", reviewer: "frontend", notes: "false positive" }),
});

// 10. Buat dan unduh export submission
await api("/api/v1/exports/generate", { method: "POST", headers: headers(true) });
const txt = await api(`/api/v1/exports/submission-ready?fmt=txt`);
// Atau langsung untuk diunduh browser:
window.open(`${API_BASE}/api/v1/exports/submission-ready?fmt=txt`, "_blank");
```

Untuk operasi jeda, lanjut, dan batal:

```ts
await api("/api/v1/discovery/pause", {
  method: "POST",
  headers: headers(true),
  body: JSON.stringify({ job_id: job.id }),
});
```

## Catatan tampilan

- Tampilkan `paused` dan `pause_reason` dari `/api/v1/ai/status` supaya operator
  tahu kapan klasifikasi AI sedang berhenti karena allowance habis.
- Selalu tampilkan `requires_human_review`. AI tidak pernah menyetujui submit
  secara otomatis.
- `confidence_score` adalah heuristik, bukan probabilitas statistik.
- Hanya kandidat berstatus `APPROVED` yang muncul di `submission_ready.txt`.
- Banyak situs judol memblokir IP datacenter. Kandidat seperti itu tidak punya
  `pages`, tetapi tetap bisa diklasifikasi dari judul dan cuplikan pencarian.
  Buktinya bertipe `evidence.kind = "search_result"`. Jangan asumsikan setiap
  kandidat punya `pages`.
- `POST /api/v1/exports/generate` aman dipanggil saat job sedang berjalan.
