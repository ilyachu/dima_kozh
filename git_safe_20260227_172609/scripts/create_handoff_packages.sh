#!/usr/bin/env bash
set -euo pipefail

ROOT_DIR="$(cd "$(dirname "$0")/.." && pwd)"
cd "$ROOT_DIR"

TS="$(date +%Y%m%d_%H%M%S)"
GIT_SAFE_DIR="git_safe_${TS}"
DATA_DIR="data_package_${TS}"

mkdir -p "$GIT_SAFE_DIR" "$DATA_DIR"

# Git-safe package: code + docs + deploy files, no secrets/data
cp -R src README.md requirements.txt .env.example .gitignore .dockerignore Dockerfile docker-compose.yml scripts deploy pytest.ini "$GIT_SAFE_DIR"/

# Data package: database + exports only
mkdir -p "$DATA_DIR/data" "$DATA_DIR/exports"
if [ -f data/listings.db ]; then
  cp data/listings.db "$DATA_DIR/data/"
fi
if compgen -G "exports/*.xlsx" > /dev/null; then
  cp exports/*.xlsx "$DATA_DIR/exports/"
fi
if compgen -G "exports/*.csv" > /dev/null; then
  cp exports/*.csv "$DATA_DIR/exports/"
fi

cat > "$GIT_SAFE_DIR/HANDOFF_GIT.md" <<'MD'
# Git-safe package

## Contains
- Source code (`src`)
- Docker/deploy files
- `.env.example`
- README and scripts

## Does not contain
- `.env` secrets
- runtime logs
- local DB/export data

## Quick start
1. `cp .env.example .env`
2. fill `TELEGRAM_API_KEY`
3. `docker compose up -d --build`
MD

cat > "$DATA_DIR/HANDOFF_DATA.md" <<'MD'
# Data package

## Contains
- `data/listings.db`
- latest `exports/*.xlsx` and `exports/*.csv`

## How to apply on server
- place `listings.db` into project `data/`
- place exports into project `exports/` (optional)
MD

zip -r "${GIT_SAFE_DIR}.zip" "$GIT_SAFE_DIR" >/dev/null
zip -r "${DATA_DIR}.zip" "$DATA_DIR" >/dev/null

echo "Created: ${GIT_SAFE_DIR}.zip"
echo "Created: ${DATA_DIR}.zip"
