# FRONTEND_GUIDE

Panduan untuk agen yang membangun frontend JUDOLINT. Dokumen ini menjelaskan apa
yang harus dibangun, endpoint yang dipakai, dan aturan yang tidak boleh dilanggar.
Kontrak data lengkap ada di `docs/FRONTEND_INTEGRATION.md` dan `docs/API_REFERENCE.md`.

Tulis UI dan teks dalam bahasa Indonesia. Backend memakai istilah: discovery, job,
candidate, evidence, review, export, submission.

## 1. Konteks singkat

Backend ini OSINT untuk menemukan dan memverifikasi situs judi online. Frontend
adalah alat kerja operator: menjalankan discovery, memeriksa hasil, meninjau bukti,
menyetujui kandidat, lalu mengunduh daftar URL siap submit. Frontend hanya bicara
ke REST API backend. Frontend tidak mengakses database, kredensial provider, atau
Token Harbor.

Base URL development: `http://127.0.0.1:8000`. Prefix API: `/api/v1`.
Swagger: `/docs`. OpenAPI: `/openapi.json`.

## 2. Aturan wajib

- Selalu pakai field dan enum persis seperti di kontrak. Jangan menebak bentuk respons.
- `latest_classification` dan `confidence_score` bisa `null`. Tangani sebagai
  "belum dianalisis", bukan error.
- AI tidak pernah menyetujui. `requires_human_review` selalu `true`. Keputusan akhir
  ada di operator.
- `confidence_score` adalah heuristik, bukan probabilitas statistik. Beri label jujur.
- Export hanya memuat kandidat berstatus `APPROVED`. Tampilkan jumlah APPROVED vs
  yang belum, supaya operator paham kenapa file masih pendek.
- Jangan auto-submit ke dashboard IMPHNEN. Backend tidak melakukan itu dan UI juga
  tidak boleh.
- Jangan menaruh kredensial Token Harbor atau Tavily di browser. Hanya backend yang
  memegangnya. Token API (bila `API_AUTH_TOKEN` diisi) dipakai untuk endpoint mutasi.
- Provider bisa `available=false` (misal SearXNG atau Obscura tidak jalan). Itu
  normal. Jangan tampilkan sebagai error fatal.

## 3. Halaman

### 3.1 Status

- `GET /health`
- `GET /api/v1/system/status`

Tampilkan: status app, versi, `worker_running`, daftar `providers` dengan badge
available dan `detail`, serta `counts`.

### 3.2 AI

- `GET /api/v1/ai/status`

Tampilkan: `selected_model`, `free_models`, bar `used_pct`, `reset_at`, dan `usage`
(request, cache hit, cache miss, gagal, token input, token output). Jika
`paused=true`, tampilkan banner berisi `pause_reason` dan jelaskan bahwa klasifikasi
tetap jalan memakai aturan deterministik. Jangan blokir discovery hanya karena AI
dijeda.

### 3.3 Discovery

- `POST /api/v1/discovery/preview` untuk melihat query sebelum dijalankan.
- `POST /api/v1/discovery/start` untuk memulai.

Form discovery: `providers` (disable yang tidak available), `categories`,
`query_limit`, `max_results`, dan toggle `scrape`, `analyze`, `render`,
`process_pending`, `expand_subdomains`. Simpan `job.id` dari respons.

### 3.4 Jobs

- `GET /api/v1/jobs` dengan filter `state`.
- `GET /api/v1/jobs/{job_id}` untuk detail dan polling.
- `POST /api/v1/discovery/pause|resume|cancel` dengan body `{ "job_id": "..." }`.
- `POST /api/v1/jobs/{job_id}/retry` untuk job gagal.

Tampilkan `progress_message`, progress bar dari angka di `stats`, dan tombol aksi
sesuai state.

### 3.5 Kandidat

- `GET /api/v1/candidates` dengan filter `review_status`, `classification`, `host`,
  `q`, `limit`, `offset`.
- `GET /api/v1/urls` mengembalikan semua URL sekaligus tanpa paginasi. Query:
  `classification`, `review_status`, `positive_only`, `fmt` (`json` atau `txt`),
  `limit`. Pakai `fmt=txt` untuk daftar URL satu per baris.

Default yang disarankan: `review_status=NEEDS_REVIEW`. Sembunyikan atau turunkan
prioritas `NON_GAMBLING`. Urutkan tampilan berdasarkan kekuatan label (lihat bagian 5).

### 3.6 Detail kandidat

- `GET /api/v1/candidates/{candidate_id}`
- `POST /api/v1/candidates/{candidate_id}/review` body
  `{ "decision": "APPROVED", "reviewer": "...", "notes": "..." }`
- `POST /api/v1/candidates/{candidate_id}/analyze` body `{ "force": false }` untuk
  analisis ulang.
- `GET /api/v1/evidence/{evidence_id}`
- `GET /api/v1/evidence/{evidence_id}/screenshot` (PNG, bila ada)

Tampilkan: sumber discovery (`sources`), klasifikasi terbaru dan riwayatnya,
evidence (excerpt mentah, `matched_keywords`, `indicator_categories`, `source_url`),
daftar halaman (`pages`), dan riwayat review. Tombol keputusan:
`APPROVED`, `REJECTED`, `INSUFFICIENT_EVIDENCE`, dengan catatan.

### 3.7 Export

- `POST /api/v1/exports/generate`
- `GET /api/v1/exports/submission-ready?fmt=txt` atau `?fmt=csv`
- `GET /api/v1/exports/history`

Tampilkan aturan format URL kompetisi: http atau https, tanpa port, bukan alamat IP
atau localhost, maksimal 300 karakter. Ingatkan bahwa pemeriksaan duplikat global
ada di dashboard IMPHNEN, bukan di backend ini.

- `POST /api/v1/candidates/{id}/package` membuat `claims.json` + dossier PDF untuk
  satu kandidat. Isi request opsional: `contact`, `team`, `category_claim`, `cluster`.
- `POST /api/v1/exports/packages` membuat paket untuk semua kandidat APPROVED.
- File tersimpan di `output/packages/<seed_domain>/`.

## 4. Endpoint ringkas

| Method | Path | Auth |
|---|---|---|
| GET | `/health` | tidak |
| GET | `/api/v1/system/status` | tidak |
| GET | `/api/v1/ai/status` | tidak |
| POST | `/api/v1/discovery/preview` | tidak |
| POST | `/api/v1/discovery/start` | ya |
| POST | `/api/v1/discovery/pause` | ya |
| POST | `/api/v1/discovery/resume` | ya |
| POST | `/api/v1/discovery/cancel` | ya |
| GET | `/api/v1/jobs` | tidak |
| GET | `/api/v1/jobs/{job_id}` | tidak |
| POST | `/api/v1/jobs/{job_id}/retry` | ya |
| GET | `/api/v1/candidates` | tidak |
| GET | `/api/v1/candidates/{candidate_id}` | tidak |
| POST | `/api/v1/candidates/{candidate_id}/analyze` | ya |
| POST | `/api/v1/candidates/{candidate_id}/review` | ya |
| GET | `/api/v1/evidence/{evidence_id}` | tidak |
| GET | `/api/v1/evidence/{evidence_id}/screenshot` | tidak |
| GET | `/api/v1/urls` | tidak |
| POST | `/api/v1/candidates/{candidate_id}/package` | ya |
| POST | `/api/v1/exports/packages` | ya |
| POST | `/api/v1/exports/generate` | ya |
| GET | `/api/v1/exports/submission-ready` | tidak |
| GET | `/api/v1/exports/history` | tidak |

Kolom Auth "ya" berarti wajib `Authorization: Bearer <token>` bila backend memakai
`API_AUTH_TOKEN`.

## 5. Enum dan urutan tampilan

```
Job.state / requested_state : QUEUED RUNNING PAUSED COMPLETED FAILED CANCELLED INTERRUPTED
review_status               : NEEDS_REVIEW APPROVED REJECTED INSUFFICIENT_EVIDENCE
classification              : HIGH_CONFIDENCE_GAMBLING PROBABLE_GAMBLING AFFILIATE_OR_PROMOTION
                              GAMBLING_RELATED_NON_OPERATOR NON_GAMBLING
                              INSUFFICIENT_EVIDENCE UNREACHABLE
classification.source       : rules ai manual
evidence.kind               : text keyword metadata search_result screenshot
```

Urutan prioritas tampilan kandidat (yang paling perlu diperiksa dulu):

1. HIGH_CONFIDENCE_GAMBLING
2. PROBABLE_GAMBLING
3. AFFILIATE_OR_PROMOTION
4. GAMBLING_RELATED_NON_OPERATOR
5. INSUFFICIENT_EVIDENCE
6. UNREACHABLE
7. NON_GAMBLING

## 6. Perilaku integrasi

- Polling job setiap 1 sampai 2 detik. Berhenti saat `COMPLETED`, `FAILED`, atau
  `CANCELLED`. Batalkan polling saat komponen unmount.
- `stats` pada job memuat: `search_queries`, `discovered_results`, `unique_candidates`,
  `scraped_pages`, `failed_urls`, `ai_classifications`, `cached_classifications`,
  `rule_classifications`, `subdomains_found`, `subdomains_added`, `approved_candidates`,
  dan kadang `provider_errors`. Toleran ke key tambahan atau nilai 0.
- Error respons berbentuk `{ "detail": "pesan" }` dengan status 400, 401, 404, 409,
  422, atau 500. Tampilkan `detail` apa adanya.
- Job dengan analisis AI bisa berjalan lama karena rate limit free. Tampilkan progres,
  bukan spinner tanpa keterangan.
- Kandidat yang belum dianalisis belum punya `latest_classification`. Beri tombol
  "Analisis" yang memanggil endpoint analyze.
- Banyak situs judol memblokir IP datacenter. Kandidat seperti itu tidak punya
  `pages`, tetapi tetap bisa diklasifikasi dari judul dan cuplikan pencarian dengan
  `evidence.kind = "search_result"`. Jangan asumsikan setiap kandidat punya halaman.
- Export boleh dipanggil saat job berjalan. Backend sudah aman untuk itu.

## 7. Integrasi teknis

- Generate tipe dari OpenAPI:
  ```
  npx openapi-typescript http://127.0.0.1:8000/openapi.json -o src/api-types.ts
  ```
- Bungkus fetch jadi satu helper. Ambil base URL dari env (misal
  `VITE_API_BASE_URL`). Sisipkan token bila ada. Tangani error `{ detail }`.
- Untuk deploy, set `CORS_ORIGINS` backend ke origin frontend. Jangan andalkan `*`
  di produksi.
- Jangan pernah menaruh kredensial provider di bundle browser.

Contoh helper minimal:

```ts
const API = import.meta.env.VITE_API_BASE_URL ?? "http://127.0.0.1:8000";
const TOKEN = import.meta.env.VITE_API_TOKEN ?? "";

export async function api<T>(path: string, init: RequestInit = {}): Promise<T> {
  const headers = new Headers(init.headers);
  if (init.body) headers.set("Content-Type", "application/json");
  if (TOKEN) headers.set("Authorization", `Bearer ${TOKEN}`);
  const res = await fetch(`${API}${path}`, { ...init, headers });
  if (!res.ok) {
    const body = await res.json().catch(() => ({ detail: res.statusText }));
    throw new Error(body.detail ?? `HTTP ${res.status}`);
  }
  return res.json() as Promise<T>;
}
```

Alur pemakaian singkat:

```ts
// mulai discovery
const job = await api<{ id: string }>("/api/v1/discovery/start", {
  method: "POST",
  body: JSON.stringify({ providers: ["tavily"], query_limit: 10, scrape: true, analyze: true }),
});

// polling sampai selesai
async function poll(id: string) {
  for (;;) {
    const j = await api<{ state: string }>(`/api/v1/jobs/${id}`);
    if (["COMPLETED", "FAILED", "CANCELLED"].includes(j.state)) return j;
    await new Promise((r) => setTimeout(r, 1500));
  }
}

// daftar kandidat yang perlu ditinjau
const page = await api<{ items: any[] }>("/api/v1/candidates?review_status=NEEDS_REVIEW&limit=50");

// setujui kandidat
await api(`/api/v1/candidates/${id}/review`, {
  method: "POST",
  body: JSON.stringify({ decision: "APPROVED", reviewer: "operator", notes: "bukti cukup" }),
});

// hasilkan dan unduh export
await api("/api/v1/exports/generate", { method: "POST" });
window.open(`${API}/api/v1/exports/submission-ready?fmt=txt`, "_blank");
```

## 8. Batasan backend yang memengaruhi UI

- Rate limit model AI free ketat (sekitar satu permintaan per belasan detik saat
  burst). Jalankan discovery dalam batch kecil dan beri umpan balik progres.
- Satu job diproses satu per satu oleh worker. Job berikutnya menunggu.
- SearXNG dan Obscura opsional. Kalau mati, backend tetap jalan dengan scraping
  statis. Jangan kunci fitur utama pada keduanya.
- Banyak hasil discovery akan tidak relevan. Filter dan sorting di UI sangat penting.

## 9. Urutan pengerjaan

1. MVP: Status, AI, mulai job, polling, daftar kandidat, detail, review, export.
2. Penyempurnaan: filter lanjutan, sorting, bulk review, empty state, toast, skeleton.
3. Lanjutan: grafik statistik, SSE/WebSocket, autentikasi dan peran operator.

## 10. Bisa diminta ke backend

Fitur berikut belum ada dan bisa ditambahkan di backend bila frontend butuh:

- bulk review untuk menyetujui banyak kandidat sekaligus,
- endpoint ringkasan statistik (jumlah per label, per hari),
- SSE atau WebSocket untuk progres job tanpa polling,
- endpoint untuk memproses semua kandidat yang belum dianalisis.

Ajukan permintaan lewat pemilik backend. Jangan mengarang endpoint yang tidak ada.

## 11. Checklist selesai

- Semua enum dan field sesuai kontrak.
- Null `latest_classification` ditangani.
- Review memaksa keputusan manusia dengan catatan.
- Export menonjolkan jumlah APPROVED dan aturan format URL.
- Banner AI paused tampil saat allowance habis.
- CORS dan token dikonfigurasi lewat environment.
- Tidak ada kredensial sensitif di bundle browser.
- Tidak ada auto-submit ke IMPHNEN.
