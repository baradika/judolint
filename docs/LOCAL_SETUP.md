# LOCAL_SETUP

Panduan memasang dan menjalankan backend JUDOLINT di mesin lokal.

Repo ini monorepo: backend di akar, frontend di folder `frontend/`.

## Cara tercepat (Docker, satu perintah)

Ini cara yang disarankan untuk partner frontend. Hanya butuh Docker.

```bash
./run.sh
```

Yang dilakukan skrip:

1. Membuat `.env` dari `.env.example` bila belum ada.
2. Membangun image dan menjalankan container backend.
3. Menunggu sampai `GET /health` merespons.
4. Menampilkan URL backend dan Swagger.

Varian:

```bash
./run.sh full     # backend + SearXNG + Obscura (menambahkan token Obscura ke .env)
./run.sh logs     # ikuti log backend
./run.sh down     # hentikan semua service
```

Atau lewat Makefile:

```bash
make up      # backend saja
make full    # backend + SearXNG + Obscura
make down
make logs
make seed    # tambah kandidat sintetis di dalam container
```

Data persisten di `./data`, `./output`, dan `./evidence` pada host, jadi tidak
hilang saat container dihentikan.

## Kebutuhan

- Docker (untuk cara di atas), atau
- Python 3.11 atau lebih baru untuk menjalankan tanpa Docker.
- Koneksi internet bila ingin memakai Tavily atau Token Harbor.
- Obscura opsional, hanya untuk rendering JavaScript.

## 1. Virtual environment (tanpa Docker)

Lingkungan Python global kadang sudah rusak oleh konflik paket. Selalu pakai venv.

```bash
cd /home/b4r/cysec/hackathon/imphnen/303
python3 -m venv .venv
.venv/bin/python -m pip install --upgrade pip
.venv/bin/python -m pip install -r requirements-dev.txt
```

`requirements.txt` berisi dependensi runtime. `requirements-dev.txt` menambah pytest dan Playwright.

## 2. Konfigurasi environment

```bash
cp .env.example .env
```

Isi nilai yang diperlukan. Ringkasan variabel penting:

| Variabel | Keterangan |
|---|---|
| `DATABASE_URL` | Lokasi SQLite, default `sqlite:///./data/judolint.db` |
| `TAVILY_API_KEY` | Kunci Tavily. Kosong membuat Tavily tidak tersedia |
| `SEARXNG_BASE_URL` | URL instance SearXNG yang Anda kendalikan, dengan output JSON aktif |
| `TOKENHARBOR_BASE_URL` | Base URL provider OpenAI-compatible. Untuk Hackathon 303 pakai Netra: `https://api.netraruntime.com/v1`. Untuk Token Harbor: `https://tokenharbor.ai/v1` |
| `TOKENHARBOR_API_KEY` | Kunci API provider AI (Netra atau Token Harbor) |
| `TOKENHARBOR_MODEL` | Model AI. Untuk Netra: `deepseek/deepseek-v4.1-flash:uncensored` |
| `AI_ALLOWANCE_CHECK` | `false` untuk Netra (tanpa endpoint allowance), `true` untuk Token Harbor (pemilihan model `:free` dinamis) |
| `CONTACT_EMAIL` | Kontak yang dicantumkan di `claims.json` |
| `OBSCURA_CDP_URL` | Default `ws://127.0.0.1:9222` |
| `RENDER_ENABLED` | `true` atau `false` untuk rendering JavaScript |
| `API_AUTH_TOKEN` | Bila diisi, semua endpoint yang mengubah data butuh Bearer token |
| `ALLOW_PRIVATE_NETWORK` | Biarkan `false`. Jangan diaktifkan pada deployment yang menghadap jaringan publik |

File `.env` tidak masuk Git. Jangan menaruh kredensial di dalam kode.

## 3. Inisialisasi database

```bash
.venv/bin/python -m scripts.init_db
```

Perintah ini membuat tabel SQLite jika belum ada. Tidak menghapus data yang sudah ada.

## 4. Obscura (opsional)

Rendering JavaScript memerlukan Obscura. Static scraping tetap berfungsi tanpa Obscura.

Unduh binary:

```bash
bash scripts/download_obscura.sh
```

Jalankan server CDP pada terminal terpisah:

```bash
./bin/obscura serve --port 9222
```

Catatan keamanan: Obscura secara default menolak loopback dan alamat privat
untuk navigasi. Jangan mengaktifkan `--allow-private-network` kecuali untuk uji
lokal yang Anda kendalikan.

Bila endpoint CDP tidak dapat dijangkau, backend otomatis memakai static scraping
untuk semua halaman.

## 4b. SearXNG (opsional)

SearXNG adalah metasearch engine open source untuk discovery sekunder. Dia
dijalankan sendiri, bukan layanan dengan kunci API. Instance publik biasanya
memblokir output JSON dan penanganan backend tidak mem-bypass pembatasannya, jadi
self-host adalah cara yang andal.

Cara cepat dengan Docker:

```bash
bash scripts/run_searxng.sh
```

Skrip membuat `searxng/settings.yml` dengan format JSON aktif, menjalankan
container di `127.0.0.1:8888`, lalu menampilkan perintah uji. Direktori `searxng/`
berisi `secret_key` dan sudah masuk `.gitignore`.

Setelah container jalan, set di `.env`:

```
SEARXNG_BASE_URL=http://127.0.0.1:8888
```

Verifikasi:

```bash
curl -s "http://127.0.0.1:8888/search?q=contoh&format=json" | head -c 300
```

Bila mengembalikan JSON berisi `results`, instance siap. Bila mengembalikan HTML
atau 403, format JSON belum aktif. Pastikan `search.formats` memuat `json`.

Catatan: kalau memakai instance SearXNG milik orang lain, hanya pakai yang
mengizinkan permintaan JSON. Jangan mengakali anti-bot atau batasannya.

## 5. Menjalankan aplikasi

Satu perintah untuk development (server plus worker dalam proses yang sama):

```bash
.venv/bin/uvicorn judolint.main:app --host 127.0.0.1 --port 8000 --reload
```

Worker jalan otomatis di dalam proses server saat `WORKER_ENABLED=true`.

Menjalankanworker secara terpisah (misalnya ketika `WORKER_ENABLED=false` di server):

```bash
.venv/bin/python -m judolint.worker
```

Menghentikan aplikasi: tekan `Ctrl+C`.

## 6. Menjalankan test

```bash
.venv/bin/python -m pytest -q
```

Hanya test live (butuh kredensial atau Obscura jalan):

```bash
.venv/bin/python -m pytest -m live -q
```

## 7. Migrasi database

Proyek ini memakai `create_all` yang aman untuk SQLite. Menjalankan ulang
`scripts.init_db` menambah tabel yang belum ada tanpa menghapus data. Untuk
perubahan skema yang kompleks, buat migrasi eksplisit dan backup file `.db`
terlebih dahulu.

## Variabel lingkungan lengkap

Lihat `.env.example`. Semua nilai memiliki default yang aman untuk development.
