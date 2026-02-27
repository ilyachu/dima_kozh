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
