#!/usr/bin/env bash
# Keiro × Mage — one-command download + setup.
#
#   curl -fsSL https://raw.githubusercontent.com/Keirolabs-API/Keiro-mage/main/install.sh | bash
#
#   # or, from a clone of this repo:
#   git clone https://github.com/Keirolabs-API/Keiro-mage.git && cd Keiro-mage && ./install.sh
#
# Lays out a runnable Mage project (the bundled `keiro_app`) wired with the
# Keiro blocks, creates a venv, installs Mage, and writes your Keiro key to
# `.env.keiro`. Re-runnable. Env overrides: APP_DIR, KEIRO_API_KEY, REPO.
set -euo pipefail

APP_DIR="${APP_DIR:-keiro-mage-app}"
REPO="${REPO:-https://github.com/Keirolabs-API/Keiro-mage.git}"
KEY="${KEIRO_API_KEY:-}"

command -v git >/dev/null 2>&1 || { echo "✗ git required"; exit 1; }
command -v python3 >/dev/null 2>&1 || { echo "✗ python3 required"; exit 1; }

# Source: use the repo we're sitting in if it looks like this repo, else clone.
if [ -f "keiro-integration/keiro_mage.py" ] && [ -d "keiro_app" ]; then
  SRC="$(pwd)"
else
  echo "▶ Fetching Keiro × Mage…"
  SRC="$(mktemp -d)"; trap 'rm -rf "$SRC"' EXIT
  git clone --depth 1 "$REPO" "$SRC" >/dev/null
fi

echo "▶ Laying out $APP_DIR/…"
mkdir -p "$APP_DIR"
cp -r "$SRC/keiro_app/." "$APP_DIR/"
cp    "$SRC/keiro-integration/keiro_mage.py" "$APP_DIR/keiro_mage.py"
cp    "$SRC/.env.keiro.example" "$APP_DIR/.env.keiro.example"
cp    "$SRC/start_mage.sh" "$APP_DIR/start.sh"
chmod +x "$APP_DIR/start.sh"

echo "▶ Creating venv + installing Mage (this takes a minute)…"
python3 -m venv "$APP_DIR/.venv"
# shellcheck disable=SC1091
. "$APP_DIR/.venv/bin/activate"
pip install -q --upgrade pip
pip install -q mage_ai

echo "▶ Configuring Keiro key…"
if [ -z "$KEY" ]; then
  printf "Keiro API key (starts with keiro_…): "
  read -r KEY
fi
sed "s#keiro_REPLACE_ME#$KEY#" "$APP_DIR/.env.keiro.example" > "$APP_DIR/.env.keiro"
chmod 600 "$APP_DIR/.env.keiro"

cat <<EOF

✓ Done.

  cd $APP_DIR
  ./start.sh

UI: http://localhost:6789
First-run sign-in: admin@admin.com / admin
(override with DEFAULT_OWNER_EMAIL / DEFAULT_OWNER_PASSWORD before first run.)

Docs: https://github.com/Keirolabs-API/Keiro-mage#readme
EOF