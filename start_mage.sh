#!/usr/bin/env bash
# Start Mage locally. This build (0.9.79) ships with user authentication ON,
# so it boots to a /sign-in page. Mage auto-creates a default owner account
# on first startup — sign in with:
#     email:    admin@admin.com
#     password: admin
# (override via DEFAULT_OWNER_EMAIL / DEFAULT_OWNER_PASSWORD / DEFAULT_OWNER_USERNAME
#  env vars BEFORE the first run.)
#
# Keiro API key is exposed to blocks via io_config.yaml's env_var('KEIRO_API_KEY').
#
# Usage:  ./start_mage.sh
# UI:     http://localhost:6789   (sign in, then /overview)
set -euo pipefail
cd "$(dirname "$0")"

source .venv/bin/activate

# Load .env.keiro if present (sets KEIRO_API_KEY).
[ -f .env.keiro ] && set -a && . ./.env.keiro && set +a

# Keiro: create a key (keiro_...) at https://kierolabs.space (open in a browser; it's a JS SPA)
export KEIRO_API_KEY="${KEIRO_API_KEY:-keiro_REPLACE_ME}"

# NOTE: do NOT set REQUIRE_USER_AUTHENTICATION=False — that skips owner-user
# creation and traps you in a /sign-in redirect loop. Leave auth on (default).

exec mage start keiro_app --host 0.0.0.0 --port 6789