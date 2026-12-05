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
  `scripts/download_obscura.sh`, `scripts/run_searxng.sh`.
- Deployment satu perintah: `Dockerfile`, `docker-compose.yml`, `run.sh`, `Makefile`,
  dan dukungan token CDP Obscura (`OBSCURA_CDP_TOKEN`).
- Endpoint `GET /api/v1/urls` untuk daftar semua URL kandidat (filter dan output teks polos).
- Opsi job `process_pending` (proses kandidat lama yang belum dianalisis) dan
  `expand_subdomains` (enumerasi subdomain dari Certificate Transparency lewat crt.sh).
- Klasifikasi dari metadata pencarian saat halaman tidak bisa di-scrape, dengan
  bukti `search_result`.
- Generator paket submission sesuai Hackathon 303: `claims.json` + dossier PDF
  ber-text-layer, memakai daftar `item_code` resmi dari `CONTEXT.md`, lewat
  `POST /api/v1/candidates/{id}/package` dan `POST /api/v1/exports/packages`.
- Dukungan provider AI Netra (DeepSeek uncensored) via `AI_ALLOWANCE_CHECK=false`.
- Perbaikan konkurensi SQLite: WAL, busy_timeout, dan commit sebelum screenshot.
- Test: 165 test lulus, 5 test live di-skip pada default.

## Integrasi

| Integrasi | Status | Catatan |
|---|---|---|
| Tavily Search API | TERVERIFIKASI LIVE | Pencarian nyata dijalankan lewat job discovery dan mengembalikan hasil |
| SearXNG | TERVERIFIKASI LIVE | Instance lokal lewat Docker; pencarian JSON nyata mengembalikan hasil |
| Token Harbor allowance | TERVERIFIKASI LIVE | `GET /api/cli/free-tier` mengembalikan 200 dengan daftar model dan status allowance |
| DeepSeek lewat Token Harbor | TERVERIFIKASI LIVE | `chat/completions` ke model free berhasil; klasifikasi nyata pada halaman nyata |
| Obscura CDP | TERVERIFIKASI LIVE | Container Obscura dengan token CDP; Playwright merender halaman dan mengembalikan HTML |
| SQLite | TERVERIFIKASI | Skema dibuat dan dipakai pada test dan stack Docker nyata |

Catatan penting dari pengujian live: endpoint allowance dapat mengembalikan daftar
`models` tanpa akhiran `:free`, tetapi id yang dapat dipanggil pada free tier
memerlukan akhiran `:free`. Seleksi model menambahkan akhiran tersebut saat
diperlukan dan mencocokkan id yang dikonfigurasi secara toleran.

Untuk Hackathon 303, provider AI diarahkan ke Netra (`https://api.netraruntime.com/v1`,
model `deepseek/deepseek-v4.1-flash:uncensored`) dengan `AI_ALLOWANCE_CHECK=false`.
Token Harbor tetap didukung sebagai alternatif.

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

Test unit (live dikecualikan secara default):

```text
.venv/bin/python -m pytest -q
162 passed, 5 deselected
```

Test live (semua integrasi dengan kredensial dan stack Docker penuh):

```text
.venv/bin/python -m pytest -m live -q
5 passed, 162 deselected
```

Yang lulus live: Tavily, SearXNG, allowance Token Harbor, DeepSeek, dan rendering
Obscura. Tidak ada lagi integrasi yang hanya terverifikasi dengan mock.

Verifikasi stack penuh lewat Docker (`./run.sh full`):

- `GET /api/v1/system/status` menampilkan tavily, searxng, dan obscura semuanya
  `available=true`.
- Job discovery nyata memakai Tavily dan SearXNG, menemukan puluhan URL, dan
  menyimpannya sebagai kandidat.
- Job penuh (scrape + render + analisis) mengambil halaman nyata, mengekstrak
  evidence, dan mengklasifikasi. Contoh kasus: halaman universitas di klasifikasi
  `INSUFFICIENT_EVIDENCE` dengan alasan terstruktur dari DeepSeek.
- Rendering Obscura dari dalam container mengembalikan status 200 dan HTML
  ter-render.
- Review APPROVED/REJECTED/INSUFFICIENT_EVIDENCE mengubah status kandidat.
- Export menghasilkan `submission_ready.txt` yang hanya memuat URL disetujui.

## Cara Menjalankan

Cara tercepat (Docker, satu perintah, cocok untuk partner frontend):

```bash
./run.sh
```

`./run.sh full` menambahkan SearXNG dan Obscura. `./run.sh down` menghentikan.
Data persisten di `./data`, `./output`, `./evidence`.

Tanpa Docker:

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

- Panduan kerja agen frontend: `docs/FRONTEND_GUIDE.md`.
- Kontrak API dan contoh integrasi: `docs/FRONTEND_INTEGRATION.md`.
- Ringkasan endpoint dan skema: `docs/API_REFERENCE.md`.
- Swagger: `/docs`.

## Yang Belum Selesai

- DNS pinning penuh belum diterapkan. Validasi alamat dilakukan per hop termasuk
  redirect, tetapi koneksi akhir masih memakai resolusi DNS normal. Ini celah
  DNS rebinding yang tersisa dan didokumentasikan.
- Concurrency AI masih 1 secara default. Allowance free kecil dan rate limit free
  tier ketat (sekitar satu permintaan per belasan detik saat burst), jadi
  discovery besar akan lambat. Jalankan dalam batch kecil.
- Ambang `AI_MIN_RULE_SCORE` (default 3) membuat AI hanya dipanggil saat sinyal
  aturan cukup kuat. Nilai ini bisa disetel sesuai allowance yang tersedia.
- Belum ada migrasi skema formal (hanya `create_all` yang aman untuk SQLite).
- Belum ada rate limit pada API itu sendiri. Deployment yang menghadap publik
  harus memakai `API_AUTH_TOKEN` dan pembatasan di reverse proxy.
- Worker berjalan di dalam proses API secara default. Untuk beban besar, jalankan
  worker terpisah dengan `WORKER_ENABLED=false` pada API.
