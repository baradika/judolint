# Frontend

Taruh aplikasi frontend di folder ini. Backend ada di akar repo.

Frontend hanya memanggil REST API backend. Kontraknya ada di:

- `../docs/FRONTEND_INTEGRATION.md`
- `../docs/FRONTEND_GUIDE.md`
- `<backend>/openapi.json` (bisa dipakai untuk generate tipe)

Contoh konfigurasi development:

```
VITE_API_BASE_URL=http://127.0.0.1:8000
```

Jalankan backend dari akar repo dengan `./run.sh`, lalu jalankan dev server
frontend di folder ini.
