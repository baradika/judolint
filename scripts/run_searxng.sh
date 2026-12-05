#!/usr/bin/env bash
# Menjalankan SearXNG lokal lewat Docker untuk provider discovery sekunder.
# Port host default 8888. Tambahkan format JSON agar API backend bisa memakainya.
set -euo pipefail

PORT="${SEARXNG_PORT:-8888}"
CONFIG_DIR="$(pwd)/searxng"
mkdir -p "$CONFIG_DIR"

if ! command -v docker >/dev/null 2>&1; then
  echo "Docker tidak ditemukan. Pasang Docker dulu, atau jalankan SearXNG manual." >&2
  exit 1
fi

if [ ! -f "$CONFIG_DIR/settings.yml" ]; then
  if command -v openssl >/dev/null 2>&1; then
    SECRET="$(openssl rand -hex 32)"
  else
    SECRET="$("${PYTHON:-python3}" -c 'import secrets; print(secrets.token_hex(32))')"
  fi
  cat > "$CONFIG_DIR/settings.yml" <<EOF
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
  echo "settings.yml dibuat di $CONFIG_DIR/settings.yml"
fi

if docker ps -a --format '{{.Names}}' | grep -q '^searxng$'; then
  docker rm -f searxng >/dev/null
fi

docker run -d --name searxng \
  -p "127.0.0.1:${PORT}:8080" \
  -v "$CONFIG_DIR:/etc/searxng" \
  -e "SEARXNG_BASE_URL=http://localhost:${PORT}/" \
  searxng/searxng

echo
echo "SearXNG berjalan. Uji dengan:"
echo "  curl -s 'http://127.0.0.1:${PORT}/search?q=contoh&format=json' | head -c 300"
echo
echo "Lalu set di .env:"
echo "  SEARXNG_BASE_URL=http://127.0.0.1:${PORT}"
