# IMPLEMENTATION_REPORT

Laporan implementasi backend JUDOLINT.

## Yang Sudah Ada

Tidak ada. Workspace awal hanya berisi folder kosong `judolint/`, tanpa kode,
database, atau konfigurasi. Audit lengkap ada di `docs/BACKEND_AUDIT.md`.

## Yang Diperbaiki

Karena tidak ada kode awal, tidak ada perbaikan. Sebagai gantinya, beberapa
masalah ditemukan dan diperbaiki selama pengembangan:

- Konflik `typing_extensions` pada Python global membuat FastAPI gagal diimpor.
  Solusi: virtual environment sendiri di `.venv`.
- Penulisan ulang awal crawler punya pelacakan depth yang salah. Diganti dengan
  depth eksplisit di dalam antrean prioritas.
- Ingest hasil discovery awalnya tidak idempotent, sehingga resume atau retry
  job akan melanggar unique constraint. Ditambahkan pengecekan hasil yang sudah
  ada.
- Cache klasifikasi awalnya menulis duplikat saat `force`. Diubah menjadi upsert.
- Dossier evidence awalnya mencoba `model_dump_json` pada objek ORM. Diganti
  dengan serialisasi field manual.
- Statistik job awalnya mencampur klasifikasi AI dan aturan. Dipisah menjadi
  `ai_classifications`, `cached_classifications`, dan `rule_classifications`.

## Yang Baru Dibangun

Backend lengkap, dibagi per modul:

- Konfigurasi: `judolint/config.py` dan `.env.example`.
- Database dan model SQLAlchemy: `judolint/db.py`, `judolint/models.py`.
- Normalisasi URL kompetisi dan validasi submission: `judolint/normalization.py`.
- Proteksi SSRF: `judolint/url_safety.py`.
- Generator query dan kamus indikator: `judolint/keywords.py`.
- Discovery: `judolint/discovery/` (Tavily, SearXNG, orkestrasi).
- Scraping: `judolint/scraping/` (fetcher statis, extractor, crawler, Obscura).
- Intelijen: `judolint/intelligence/` (indikator, Token Harbor, DeepSeek, classifier).
- Pipeline discovery hingga klasifikasi: `judolint/pipeline.py`.
- Worker job persisten: `judolint/jobs/worker.py`, `judolint/worker.py`.
- Evidence: `judolint/evidence.py`.
- Export submission: `judolint/export.py`.
- REST API: `judolint/api/` dan `judolint/main.py`.
- Skrip: `scripts/init_db.py`, `scripts/seed_demo.py`, `scripts/seed_synthetic.py`,
  `scripts/download_obscura.sh`.
- Test: 147 test lulus, 4 test live di-skip.

## Integrasi

| Integrasi | Status | Catatan |
|---|---|---|
| Tavily Search API | TERVERIFIKASI DENGAN MOCK | Parsing, error, retry 429, dan timeout diuji. Tidak ada `TAVILY_API_KEY`, jadi panggilan nyata belum dijalankan |
| SearXNG | TERVERIFIKASI DENGAN MOCK | Dukungan instance yang dikendalikan user, format JSON, penanganan 403 |
| Token Harbor allowance | TERVERIFIKASI SEBAGIAN | Endpoint `GET /api/cli/free-tier` dapat dijangkau (mengembalikan 401 tanpa kunci). Parsing respons diuji dengan mock. Panggilan nyata belum dijalankan karena tidak ada kunci |
| DeepSeek lewat Token Harbor | TERVERIFIKASI DENGAN MOCK | Bentuk chat completions, retry 429, timeout, auth diuji. Panggilan nyata belum dijalankan |
| Obscura CDP | BELUM TERVERIFIKASI | Binary Obscura tidak terpasang dan endpoint CDP tidak berjalan. Integrasi Playwright `connect_over_cdp` ditulis sesuai dokumentasi resmi. Static scraping sudah terbukti jalan |
| SQLite | TERVERIFIKASI | Skema dibuat dan dipakai pada test dan server nyata |

Backend tidak membutuhkan OpenCode saat runtime. Tidak ada ketergantungan MCP.

## Optimisasi AI

- Klasifikasi memakai AI hanya bila ada sinyal judi dari aturan deterministik.
  Konten tanpa indikator melewati AI sama sekali.
- Query search tidak pernah memakai AI.
- Konten dikirim ke AI maksimal 6000 karakter, dipilih dari baris yang relevan.
- Prompt ringkas, output JSON, batas output 450 token, tanpa chain of thought.
- Cache persisten dengan kunci normalized URL, content hash, model, dan versi
  prompt. Konten yang sama tidak memanggil AI dua kali.
- Model dipilih dari daftar model free pada allowance, mengutamakan DeepSeek.
- Tidak ada fallback otomatis ke model berbayar.
- Pelacakan pemakaian: jumlah request, cache hit, cache miss, request gagal,
  token input, token output.

Karena tidak ada kunci Token Harbor, angka token nyata belum diukur. Struktur
pelacakan sudah berfungsi dan diuji dengan mock.

## Hasil Testing

```text
.venv/bin/python -m pytest -q
147 passed, 4 skipped in 2.43s
```

Empat test yang di-skip adalah test live yang memerlukan kredensial atau Obscura.

Verifikasi server nyata:

- `GET /health` mengembalikan `{"status":"ok"}`.
- `POST /api/v1/discovery/preview` mengembalikan daftar query.
- `POST /api/v1/discovery/start` membuat job, worker memprosesnya sampai
  `COMPLETED`, dan mencatat provider yang tidak tersedia.
- `GET /api/v1/candidates` dan detail kandidat menampilkan kandidat sintetis
  beserta evidence dan klasifikasinya.
- `POST /api/v1/candidates/{id}/review` menyetujui kandidat.
- `POST /api/v1/exports/generate` menghasilkan 1 URL siap submit, dan
  `GET /api/v1/exports/submission-ready?fmt=txt` mengembalikan URL tersebut.
- `scripts.seed_demo` menghasilkan contoh submission dan dossier di `examples/`.

## Cara Menjalankan

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/python -m scripts.init_db
.venv/bin/uvicorn judolint.main:app --host 127.0.0.1 --port 8000
```

Worker terpisah (opsional, bila `WORKER_ENABLED=false`):

```bash
.venv/bin/python -m judolint.worker
```

## Cara Mengetes

```bash
.venv/bin/python -m pytest -q
```

Alur manual lengkap ada di `docs/TESTING_GUIDE.md`. Ringkas:

```bash
.venv/bin/python -m scripts.seed_synthetic
.venv/bin/uvicorn judolint.main:app --port 8000
curl -s http://127.0.0.1:8000/health
curl -s -X POST http://127.0.0.1:8000/api/v1/discovery/preview \
  -H 'content-type: application/json' -d '{"categories":["direct"],"max_queries":5}'
```

## Panduan Frontend

- Kontrak API dan contoh integrasi: `docs/FRONTEND_INTEGRATION.md`.
- Ringkasan endpoint dan skema: `docs/API_REFERENCE.md`.
- Swagger: `/docs`.

## Yang Belum Selesai

- Verifikasi live Tavily, Token Harbor, dan DeepSeek belum dijalankan karena tidak
  ada kredensial di lingkungan ini. Test live tersedia dan akan berjalan saat
  kredensial diisi.
- Rendering Obscura belum diverifikasi terhadap instance nyata karena binary dan
  endpoint CDP belum tersedia. Kodenya mengikuti dokumentasi resmi dan akan
  diuji dengan `test_live_integrations.py` saat Obscura jalan.
- DNS pinning penuh belum diterapkan. Validasi alamat dilakukan per hop termasuk
  redirect, tetapi koneksi akhir masih memakai resolusi DNS normal. Ini celah
  DNS rebinding yang tersisa dan didokumentasikan.
- Concurrency AI masih 1 secara default. Belum disetel lebih tinggi karena
  allowance free kecil.
- Belum ada migrasi skema formal (hanya `create_all` yang aman untuk SQLite).
- Belum ada rate limit pada API itu sendiri. Deployment yang menghadap publik
  harus memakai `API_AUTH_TOKEN` dan pembatasan di reverse proxy.
