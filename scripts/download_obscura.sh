#!/usr/bin/env bash
# Download the Obscura browser binary for the current platform.
set -euo pipefail

ARCH="$(uname -m)"
OS="$(uname -s)"
DEST="${1:-./bin}"
mkdir -p "$DEST"

case "$OS-$ARCH" in
  Linux-x86_64) ASSET="obscura-x86_64-linux.tar.gz" ;;
  Linux-aarch64|Linux-arm64) ASSET="obscura-aarch64-linux.tar.gz" ;;
  Darwin-arm64) ASSET="obscura-aarch64-macos.tar.gz" ;;
  Darwin-x86_64) ASSET="obscura-x86_64-macos.tar.gz" ;;
  *) echo "platform tidak didukung: $OS-$ARCH"; exit 1 ;;
esac

URL="https://github.com/h4ckf0r0day/obscura/releases/latest/download/${ASSET}"
echo "mengunduh $URL"
curl -L "$URL" -o "$DEST/obscura.tar.gz"
tar xzf "$DEST/obscura.tar.gz" -C "$DEST"
chmod +x "$DEST/obscura" || true
echo "Obscura tersedia di $DEST/obscura"
"$DEST/obscura" --version || true
