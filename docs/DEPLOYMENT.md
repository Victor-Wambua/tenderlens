# Deployment (staging only)

Not deployed anywhere. Nothing here has been executed except the local run. **The Dockerfile and docker-compose.yml were NOT built or run (no Docker or Postgres on the development machine); they were written to be reviewed and tried on a staging host.** Do not use for production.

## Local run (verified)
```
uv sync --all-groups
uv run tenderlens --db sqlite:///./dev.db seed-demo        # synthetic data + indicators
TL_DATABASE_URL=sqlite:///./dev.db uv run tenderlens create-user you@example.test "You" --role admin
TL_DATABASE_URL=sqlite:///./dev.db TL_REFERENCE_DATE=2026-11-27 uv run uvicorn tenderlens.app:app --port 4320
```
An admin is asked to enrol TOTP at first sign-in (secret shown on the page; any authenticator app).

## Environment
See `.env.example`. Required in staging/production: `TL_SECRET_KEY`, `TL_DATABASE_URL`. Keep `TL_COMMERCIAL_EXPORTS=false`. Leave `TL_MAP_TILE_URL` empty unless a provider's terms are accepted (attribution then required).

## Staging with Docker (unverified configuration)
```
cp .env.example .env     # set TL_SECRET_KEY, POSTGRES_PASSWORD
docker compose up --build
```
The container runs `alembic upgrade head` then uvicorn on 8000 behind your TLS reverse proxy. Health: `GET /healthz`. Alembic head `0001` was verified on SQLite (upgrade, equality with the models, downgrade). Postgres-specific behaviour (ILIKE search fallback, BigInteger) has not been exercised.

## Procfile platforms
`Procfile` provides `release` (migrate) and `web` commands.

## Loading data
- Synthetic demo: `tenderlens seed-demo`.
- Files you are entitled to use: `tenderlens ingest FILE --dataset <slug> --source-url URL` (idempotent), or the admin Ingestion page (60 MB cap).
- Registry download (only after written terms confirmation): `tenderlens fetch-registry --url <file URL> --i-have-reviewed-terms`, then `ingest`.
- After any ingest the indicators are recomputed; verify with `tenderlens indicators --verify`.

## Backup and recovery notes
- SQLite (dev only): `tenderlens backup /path/copy.db` (file copy; stop writes or use `sqlite3 .backup` for a consistent copy).
- Postgres: nightly `pg_dump -Fc`, keep 14 daily + 8 weekly, copy off-host, **restore-test monthly** (not yet drilled).
- Uploads volume (`TL_UPLOAD_DIR`) must be backed up with the database; observation rows reference file names.
- Raw releases are the source of truth for normalised tables; a corrupted normalised table can be rebuilt by re-normalising from `raw_releases`, but accepted corrections live in `record_history` and `awards.link_locked` and must be in the backup.
- Rollback: `alembic downgrade -1` then redeploy the previous image.

## Operations checklist before inviting pilot users
TLS on; `TL_SECURE_COOKIES=true`; secret set; admin accounts with TOTP; backup job running; privacy notice and legal review done; PPRA reuse position known; monitoring on `/healthz`.
