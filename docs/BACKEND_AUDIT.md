# BACKEND_AUDIT

Audit dilakukan sebelum implementasi dimulai.

## Kondisi awal workspace

Isi direktori kerja saat audit:

- `303/` hanya berisi satu subfolder kosong bernama `judolint/`.
- Tidak ada file sumber, dokumentasi, database, atau konfigurasi.
- Tidak ada repository Git.

Kesimpulan: workspace kosong. Tidak ada kode atau data yang perlu dipertahankan, sehingga backend dibangun dari nol.

## Klasifikasi fitur awal

| Komponen | Status |
|---|---|
| Konfigurasi environment | MISSING |
| Database dan model | MISSING |
| FastAPI dan health check | MISSING |
| Discovery provider | MISSING |
| Query generator | MISSING |
| URL normalization | MISSING |
| Scraper statis | MISSING |
| Obscura dan rendering | MISSING |
| Evidence extraction | MISSING |
| Integrasi DeepSeek lewat Token Harbor | MISSING |
| Background job | MISSING |
| Human review | MISSING |
| Submission export | MISSING |
| REST API untuk frontend | MISSING |
| Automated tests | MISSING |
| Dokumentasi | MISSING |

Tidak ada komponen WORKING, PARTIAL, BROKEN, REDUNDANT, atau UNVERIFIED pada kondisi awal karena memang belum ada implementasi.

## Catatan lingkungan

- Python 3.14 tersedia. Lingkungan Python global memiliki konflik `typing_extensions` yang membuat FastAPI gagal diimpor, jadi proyek memakai virtual environment sendiri di `.venv/`.
- Dependensi inti (FastAPI, SQLAlchemy, httpx, BeautifulSoup4, Playwright, OpenAI) sudah dapat dipasang di `.venv`.
- Obscura belum terpasang pada awal audit. Rendering JavaScript bergantung pada endpoint CDP Obscura yang dijalankan terpisah.

## Keputusan arsitektur

- Backend: FastAPI, SQLAlchemy 2.0, SQLite, Pydantic v2, httpx, BeautifulSoup4.
- Job sederhana memakai worker berbasis thread di dalam proses aplikasi, dengan opsi menjalankan worker terpisah. Tidak memakai Redis, Celery, atau broker pesan karena belum diperlukan.
- Klasifikasi memakai aturan deterministik lebih dulu. DeepSeek hanya dipanggil untuk kandidat yang punya sinyal judi, dengan cache persisten.
- Model AI dipilih dinamis dari daftar model free pada endpoint allowance Token Harbor. Tidak ada fallback ke model berbayar.

## Peningkatan yang direkomendasikan berikutnya

- Tambah provider discovery publik lain di balik antarmuka provider yang sama (misalnya Common Crawl).
- Tambah DNS pinning penuh pada fetcher untuk menutup sisa celah DNS rebinding.
- Tambah autentikasi berbasis peran bila backend diekspos ke lebih dari satu operator.
- Tambah paginasi cursor bila jumlah kandidat sudah besar.
