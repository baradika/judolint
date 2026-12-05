# JUDOLINT Backend

Backend OSINT untuk penemuan, scraping, dan analisis situs yang diduga terkait
perjudian online di Indonesia. Backend ini menyediakan REST API untuk frontend,
job background yang persisten, penyimpanan evidence, peninjauan manusia, dan
export daftar URL siap submit ke IMPHNEN.

## Kemampuan utama

- Discovery lewat Tavily Search API dan SearXNG yang dapat dikonfigurasi.
- Generator query deterministik dari kata kunci Indonesia dan Inggris. Tidak memakai token AI.
- Normalisasi URL dan deduplikasi sesuai aturan kompetisi.
- Scraper statis httpx dan BeautifulSoup4 dengan proteksi SSRF.
- Rendering JavaScript lewat Obscura melalui CDP dan Playwright.
- Ekstraksi indikator judi berbasis aturan.
- Klasifikasi DeepSeek lewat Token Harbor dengan pemilihan model free dinamis dan cache.
- Job background persisten: start, pause, resume, cancel, retry.
- Peninjauan manusia untuk approve atau reject kandidat.
- Export submission TXT, CSV, dan dossier evidence.

## Dokumentasi

- `docs/BACKEND_AUDIT.md` - audit kondisi awal workspace.
- `docs/LOCAL_SETUP.md` - cara memasang dan menjalankan.
- `docs/TESTING_GUIDE.md` - cara menguji alur utama dan skenario gagal.
- `docs/FRONTEND_INTEGRATION.md` - kontrak API dan contoh integrasi frontend.
- `docs/FRONTEND_GUIDE.md` - panduan kerja untuk agen yang membangun frontend.
- `docs/API_REFERENCE.md` - ringkasan endpoint.
- `IMPLEMENTATION_REPORT.md` - laporan implementasi akhir.

## Mulai cepat

Cara tercepat, tanpa memasang Python manual:

```bash
./run.sh
```

Perintah itu membuat `.env` bila belum ada, membangun image, menjalankan backend
di `http://127.0.0.1:8000`, dan menunggu sampai siap. Ini satu repo monorepo:
backend di akar, frontend di folder `frontend/`.

Varian lain:

```bash
./run.sh full     # backend + SearXNG + Obscura
./run.sh logs     # lihat log backend
./run.sh down     # hentikan semua service
```

Alternatif tanpa Docker (butuh Python 3.11+):

```bash
python3 -m venv .venv
.venv/bin/pip install -r requirements-dev.txt
cp .env.example .env
.venv/bin/python -m scripts.init_db
.venv/bin/uvicorn judolint.main:app --host 127.0.0.1 --port 8000
```

Buka `http://127.0.0.1:8000/docs` untuk Swagger UI, dan `http://127.0.0.1:8000/health` untuk health check.

Tanpa kredensial eksternal, backend tetap berjalan. Discovery akan melaporkan
provider tidak tersedia, scraping dan export tetap bisa diuji dengan data sintetis,
dan klasifikasi memakai aturan deterministik.

## Batasan

- DeepSeek hanya dipanggil ke model free yang terdaftar di allowance Token Harbor.
- Tidak ada fallback otomatis ke model berbayar.
- Tidak melakukan submit otomatis ke dashboard IMPHNEN.
- Duplikat global antar tim tidak dapat diketahui dari sisi backend ini.
