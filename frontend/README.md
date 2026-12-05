# Frontend JUDOLINT

Konsol operator untuk discovery, tinjauan bukti, review, dan ekspor. Dibangun dengan
Vite + React + TypeScript. Backend ada di akar repo.

## Halaman

- `/` — landing page Judolint.
- `/dashboard`, `/discovery`, `/jobs`, `/candidates`, `/export` — konsol operator.

## Menjalankan

Jalankan backend terlebih dahulu dari akar repo:

```bash
./run.sh                 # http://127.0.0.1:8000
```

Lalu di folder ini:

```bash
cp .env.example .env
npm install
npm run dev              # http://127.0.0.1:5173
```

## Konfigurasi

- `VITE_API_BASE_URL` — alamat backend (default `http://127.0.0.1:8000`).
- `VITE_API_TOKEN` — isi hanya bila backend memakai `API_AUTH_TOKEN`. Token dipakai
  untuk endpoint yang mengubah data. Jangan menaruh kredensial provider di sini.

## Perintah

```bash
npm run build            # tipe + build produksi
npm run lint
npm run generate:types   # regenerate tipe dari OpenAPI (backend harus jalan)
```

## Kontrak API

- `../docs/FRONTEND_GUIDE.md`
- `../docs/FRONTEND_INTEGRATION.md`
- `../docs/API_REFERENCE.md`
- Swagger backend: `http://127.0.0.1:8000/docs`
