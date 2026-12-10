#!/usr/bin/env bash
# Installer cepat untuk laptop/VPS Linux/macOS.
# Pemakaian:  bash install.sh
set -euo pipefail

need() { command -v "$1" >/dev/null 2>&1 || { echo "❌ '$1' tidak ditemukan. Install dulu."; exit 1; }; }
need python3
python3 - <<'PY'
import sys
if sys.version_info < (3, 10):
    sys.exit("❌ Butuh Python 3.10+. Versi kamu: %s" % sys.version.split()[0])
print("✅ Python", sys.version.split()[0])
PY

cd "$(dirname "$0")"
[ -d .venv ] || python3 -m venv .venv
# shellcheck disable=SC1091
. .venv/bin/activate
pip install -q --upgrade pip
pip install -q -r requirements.txt
echo "✅ Dependensi terpasang di .venv"

if [ ! -f .env ]; then
  cp .env.example .env
  echo "📝 .env dibuat dari template — isi TG_BOT_TOKEN & TG_CHAT_ID sebelum menjalankan."
else
  echo "ℹ️  .env sudah ada, tidak ditimpa."
fi

echo
echo "Tes instalasi:"
python -m scout --help >/dev/null && echo "✅ scanner siap"
echo
echo "Langkah berikutnya:"
echo "  1) nano .env                 # isi token Telegram"
echo "  2) .venv/bin/python -m scout --out reports        # scan sekali"
echo "  3) .venv/bin/python -m scout --supervise          # mode otomatis + refresh sesi 1-klik"
echo "  Baca SETUP.md untuk detail (systemd, SSH tunnel, GitHub Actions)."
