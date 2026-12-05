# TESTING_GUIDE

Panduan menguji backend tanpa frontend. Semua perintah mengasumsikan Anda berada
di akar proyek dan `.venv` sudah siap (lihat `docs/LOCAL_SETUP.md`).

## 1. Test otomatis

```bash
.venv/bin/python -m pytest -q
```

Hasil saat ini: 154 passed, 5 deselected. Test live dikecualikan dari jalannya
test default lewat konfigurasi `addopts = "-m 'not live'"`.

Test live membaca kredensial dari `.env` (atau environment) dan dijalankan terpisah:

```bash
.venv/bin/python -m pytest -m live -q
```

Hasil saat ini dengan `.env` terisi dan stack penuh jalan: 5 passed. Yang lulus
adalah Tavily, SearXNG, allowance Token Harbor, DeepSeek, dan rendering Obscura.
Test live tidak pernah dihitung lulus bila hanya memakai mock.

Agar kelima test live jalan, jalankan stack penuh lebih dulu (`./run.sh full`).
`.env` menyimpan URL host (`SEARXNG_BASE_URL=http://127.0.0.1:8888`,
`OBSCURA_CDP_URL=ws://127.0.0.1:9222`) untuk dipakai test dari host. Di dalam
container, compose menimpanya ke nama service (`http://searxng:8080` dan
`ws://obscura:9222`).

Fixture HTML sintetis ada di `tests/fixtures/`. Tidak ada temuan judi nyata yang
dipakai sebagai bukti fungsionalitas.

## 2. Menyiapkan server untuk uji manual

```bash
.venv/bin/python -m scripts.init_db
.venv/bin/python -m scripts.seed_synthetic
.venv/bin/uvicorn judolint.main:app --host 127.0.0.1 --port 8000
```

`seed_synthetic` menambah dua kandidat sintetis (domain `.test`) supaya endpoint
review dan export bisa diuji tanpa discovery nyata.

## 3. Uji alur utama

### 3.1 Health

```bash
curl -s http://127.0.0.1:8000/health
```

Harapan:

```json
{"status":"ok","app_env":"development","version":"0.1.0","database":"sqlite"}
```

### 3.2 Swagger

Buka `http://127.0.0.1:8000/docs` di browser.

### 3.3 Status sistem

```bash
curl -s http://127.0.0.1:8000/api/v1/system/status
```

Menampilkan status tavily, searxng, dan obscura, plus jumlah kandidat dan job.

### 3.4 Preview query

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/discovery/preview \
  -H 'content-type: application/json' \
  -d '{"categories":["direct","numeric"],"max_queries":5}'
```

Harapan: `count` dan daftar query. Tidak ada panggilan AI di sini.

### 3.5 Menjalankan discovery

Tanpa kredensial, discovery tetap membuat job dan mencatat provider tidak tersedia:

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/discovery/start \
  -H 'content-type: application/json' \
  -d '{"providers":["tavily"],"categories":["direct"],"query_limit":2,"scrape":false}'
```

Simpan `id`, lalu:

```bash
curl -s http://127.0.0.1:8000/api/v1/jobs/<id>
```

Harapan: `state` menjadi `COMPLETED` dan `stats.provider_errors` berisi alasan.
Dengan `TAVILY_API_KEY` valid, `stats.unique_candidates` akan lebih dari 0.

### 3.6 Melihat kandidat dan asal discovery

```bash
curl -s "http://127.0.0.1:8000/api/v1/candidates?limit=5"
curl -s http://127.0.0.1:8000/api/v1/candidates/<id>
```

Detail kandidat memuat `sources` (provider dan query asal), `evidence`, `pages`,
`classifications`, dan `reviews`.

### 3.7 Memicu scraping dan analisis satu kandidat

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/candidates/<id>/analyze \
  -H 'content-type: application/json' -d '{"force":true}'
```

Endpoint ini menjalankan scraping dan klasifikasi untuk satu kandidat.

### 3.8 Verifikasi rendering JavaScript

Rendering hanya jalan bila Obscura aktif. Lihat `docs/LOCAL_SETUP.md` untuk
menjalankan Obscura. Setelah `obscura serve --port 9222` berjalan, status
`obscura` di `/api/v1/system/status` berubah menjadi `available: true`.
Analisis sebuah halaman yang butuh JavaScript, lalu cek field `rendered` pada
`pages` di detail kandidat.

### 3.9 Memeriksa evidence

```bash
curl -s http://127.0.0.1:8000/api/v1/evidence/<evidence_id>
```

Bila evidence punya screenshot:

```bash
curl -s -o bukti.png http://127.0.0.1:8000/api/v1/evidence/<evidence_id>/screenshot
```

### 3.10 Status DeepSeek dan allowance

```bash
curl -s http://127.0.0.1:8000/api/v1/ai/status
```

Tanpa `TOKENHARBOR_API_KEY`: `configured=false`, `paused=true`, dan `pause_reason`
menjelaskan alasannya. Dengan kunci valid: `free_models` berisi daftar model free
dan `selected_model` berisi model DeepSeek free yang dipilih.

### 3.11 Review kandidat

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/candidates/<id>/review \
  -H 'content-type: application/json' \
  -d '{"decision":"APPROVED","reviewer":"saya","notes":"bukti cukup"}'
```

Ganti `decision` menjadi `REJECTED` atau `INSUFFICIENT_EVIDENCE` bila perlu.

### 3.12 Export submission

```bash
curl -s -X POST http://127.0.0.1:8000/api/v1/exports/generate
curl -s "http://127.0.0.1:8000/api/v1/exports/submission-ready?fmt=txt"
```

File hasil ada di `output/`:

- `submission_ready.txt` berisi hanya URL yang disetujui, satu per baris.
- `submission_ready.csv` memuat detail dan status duplikat lokal.
- `classified_candidates.csv` memuat semua kandidat.
- `evidence_dossiers/` memuat dossier JSON per kandidat.
- `submission_notes.md` memuat ringkasan.

## 4. Uji skenario gagal

| Skenario | Cara uji | Harapan |
|---|---|---|
| Tavily key hilang | kosongkan `TAVILY_API_KEY`, buka `system/status` | tavily `available=false` dengan alasan |
| Token Harbor key hilang | kosongkan `TOKENHARBOR_API_KEY`, buka `ai/status` | `paused=true`, AI dilewati, aturan tetap jalan |
| URL tidak valid | kirim hasil discovery dengan skema aneh | di-skip saat ingest, tidak jadi kandidat |
| URL duplikat | hasil yang sama dari dua query | satu kandidat, `source_count` bertambah |
| Website tidak merespons | analisis domain yang tidak ada | klasifikasi `UNREACHABLE` atau `INSUFFICIENT_EVIDENCE` |
| Redirect ke IP privat | dapat diuji pada unit test `test_static_fetcher` | request diblokir sebelum koneksi |
| AI timeout | unit test `test_deepseek` | error `timeout`, klasifikasi jatuh ke aturan |
| HTTP 429 | unit test `test_deepseek` dan `test_providers` | retry mengikuti `Retry-After`, lalu menyerah dengan pesan jelas |
| Allowance free habis | set `exhausted=true` (lihat `test_tokenharbor`) | AI dijeda, discovery dan scraping tetap jalan |
| Obscura tidak ada | matikan server CDP | static scraping tetap jalan, `rendered=false` |
| Rendering gagal | halaman error di browser | fallback ke hasil static |
| Database gagal | arahkan `DATABASE_URL` ke path tak bisa ditulis | server gagal start dengan pesan jelas |

## 5. Pemetaan test

- Discovery dan query: `tests/test_keywords.py`, `tests/test_providers.py`
- Normalisasi dan dedup: `tests/test_normalization.py`
- SSRF: `tests/test_url_safety.py`, `tests/test_static_fetcher.py`
- Scraping dan rendering: `tests/test_extractor.py`, `tests/test_crawler.py`
- Indikator dan klasifikasi: `tests/test_indicators.py`, `tests/test_classifier.py`
- Token Harbor dan DeepSeek: `tests/test_tokenharbor.py`, `tests/test_deepseek.py`
- Job: `tests/test_jobs.py`, `tests/test_resume_idempotency.py`
- API: `tests/test_health.py`, `tests/test_api_workflow.py`
- Export: `tests/test_export.py`
- Live: `tests/test_live_integrations.py`
