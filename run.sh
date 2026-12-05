#!/usr/bin/env bash
# Pemakaian: ./run.sh [up|full|down|logs]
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

APP_PORT="$(grep -E '^APP_PORT=' .env | tail -1 | cut -d= -f2 | tr -d '"[:space:]')"
APP_PORT="${APP_PORT:-8000}"

set_env() {
  key="$1"
  value="$2"
  if grep -q "^${key}=" .env; then
    sed -i "s|^${key}=.*|${key}=${value}|" .env
  else
    printf '%s=%s\n' "$key" "$value" >> .env
  fi
}

mkdir -p data output evidence

create_searxng_config() {
  mkdir -p searxng
  if [ ! -f searxng/settings.yml ]; then
    SECRET="$(openssl rand -hex 32 2>/dev/null || python3 -c 'import secrets;print(secrets.token_hex(32))')"
    cat > searxng/settings.yml <<EOF
use_default_settings: true
server:
  secret_key: "$SECRET"
  limiter: false
  image_proxy: false
search:
  formats:
    - html
    - json
EOF
    echo "searxng/settings.yml dibuat dengan format JSON aktif."
  fi
}

PROFILE_ARGS=()
RECREATE_ARGS=()
if [ "$COMMAND" = "full" ]; then
  create_searxng_config
  TOKEN="$(openssl rand -hex 32 2>/dev/null || python3 -c 'import secrets;print(secrets.token_hex(32))')"
  set_env OBSCURA_CDP_TOKEN "$TOKEN"
  PROFILE_ARGS=(--profile render --profile search)
  RECREATE_ARGS=(--force-recreate)
  echo "Token Obscura untuk container sudah diatur di .env."
fi

docker compose "${PROFILE_ARGS[@]}" up --build -d "${RECREATE_ARGS[@]}"

echo "Menunggu backend siap..."
for _ in $(seq 1 30); do
  if curl -fsS "http://127.0.0.1:${APP_PORT}/health" >/dev/null 2>&1; then
    break
  fi
  sleep 1
done

echo
echo "Backend : http://127.0.0.1:${APP_PORT}"
echo "Swagger : http://127.0.0.1:${APP_PORT}/docs"
echo "Health  : $(curl -s "http://127.0.0.1:${APP_PORT}/health" || echo 'belum siap, cek: ./run.sh logs')"
