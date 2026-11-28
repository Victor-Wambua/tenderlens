# TenderLens

Independent public procurement intelligence (Kenya first): searchable tenders, awards and contracts from published records, supplier and entity profiles built only from those records, transparent risk **indicators for further investigation - not allegations**, coverage-aware analytics, a map of documented projects with citizen observations kept separate from official findings, and a researcher workspace (saved searches, evidence collections, exports, source-linked reports, corrections).

**Status:** Phase B build, local only. Demonstrated on **synthetic data**; no real PPRA data loaded. The PPRA dataset declares no licence: *licence status: undeclared - reuse rights to be confirmed with PPRA*. Commercial features are off. Not deployed; not production-ready. See `STATUS.md`, `docs/ACCEPTANCE-REPORT.md`, `docs/KNOWN-LIMITATIONS.md`.

## Run it
```
uv sync --all-groups
uv run tenderlens --db sqlite:///./dev.db seed-demo
TL_DATABASE_URL=sqlite:///./dev.db uv run tenderlens create-user admin@example.test "Admin" --role admin   # prompts for a password
TL_DATABASE_URL=sqlite:///./dev.db TL_REFERENCE_DATE=2026-11-27 uv run uvicorn tenderlens.app:app --port 4320
```
Open http://localhost:4320 . Privileged roles must enrol in TOTP at first sign-in (secret shown on the account page).

## Test and check
```
uv run pytest --cov=tenderlens          # 584 tests incl. Playwright browser tests (axe sweep, keyboard, print, layout) (needs Chromium; see tests/e2e/conftest.py)
uv run pytest --ignore=tests/e2e        # without a browser (skips the e2e folder)
uv run ruff check src tests migrations && uv run mypy src && uv run bandit -r src -q && uv run pip-audit
uv run python tools/capture_screenshots.py   # docs/screenshots
```

## Data commands
`tenderlens ingest FILE --dataset <slug>` (idempotent) | `tenderlens fetch-registry --url ... --i-have-reviewed-terms` (guarded, never run automatically) | `tenderlens indicators [--verify]` | `tenderlens quality-report` | `tenderlens import-documents CSV` | `tenderlens backup DEST`.

## Documentation (`docs/`)
ARCHITECTURE, DATA-SOURCES, METHODOLOGY, SECURITY, API (+ openapi.json), DEPLOYMENT, PILOT, USER-GUIDE, KNOWN-LIMITATIONS, DECISIONS, COVERAGE, DESIGN-FIDELITY, ACCEPTANCE-REPORT, screenshots/. Design package: `design/` (Phase A; its prototype can be served with `node tools/serve.mjs design 4320`).

## Layout
`src/tenderlens` application | `migrations` Alembic | `tests` | `data/fixtures` synthetic OCDS | `deploy`-related: `Dockerfile`, `docker-compose.yml`, `Procfile`, `.github/workflows/ci.yml` (written, never run) | `tools/` design-phase scripts and `capture_screenshots.py`.
