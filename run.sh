#!/usr/bin/env bash
# Setup dan jalankan backend JUDOLINT dengan satu perintah.
#
#   ./run.sh            backend saja (paling cepat, langsung jalan)
#   ./run.sh full       backend + SearXNG + Obscura
#   ./run.sh down       hentikan semua service
#   ./run.sh logs       lihat log backend
set -euo pipefail
cd "$(dirname "$0")"

COMMAND="${1:-up}"

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker tidak ditemukan. Pasang Docker lalu ulangi." >&2
  exit 1
fi

if [ "$COMMAND" = "down" ]; then
  docker compose --profile render --profile search down
  exit 0
fi

if [ "$COMMAND" = "logs" ]; then
  docker compose logs -f backend
  exit 0
fi

if [ ! -f .env ]; then
  cp .env.example .env
  echo ".env dibuat dari .env.example. Isi kredensial bila perlu."
fi

mkdir -p data output evidence

PROFILE_ARGS=()
if [ "$COMMAND" = "full" ]; then
  if [ -z "${OBSCURA_CDP_TOKEN:-}" ] && ! grep -q '^OBSCURA_CDP_TOKEN=.\+' .env; then
    TOKEN="$(openssl rand -hex 32 2>/dev/null || python3 -c 'import secrets;print(secrets.token_hex(32))')"
    echo "OBSCURA_CDP_TOKEN=$TOKEN" >> .env
    echo "OBSCURA_CDP_URL=ws://obscura:9222" >> .env
    echo "SEARXNG_BASE_URL=http://127.0.0.1:8888" >> .env
    echo "Menambahkan token Obscura dan base URL ke .env."
  fi
  PROFILE_ARGS=(--profile render --profile search)
fi

docker compose "${PROFILE_ARGS[@]}" up --build -d

echo "Menunggu backend siap..."
for _ in $(seq 1 30); do
  if curl -fsS http://127.0.0.1:8000/health >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

echo
echo "Backend : http://127.0.0.1:8000"
echo "Swagger : http://127.0.0.1:8000/docs"
echo "Health  : $(curl -s http://127.0.0.1:8000/health || echo 'belum siap, cek: ./run.sh logs')"
