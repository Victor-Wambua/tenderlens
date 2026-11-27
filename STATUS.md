# TenderLens - Status

**Phase A (design):** complete. **Phase B (build):** complete for the local MVP; awaiting founder review. Not deployed, no GitHub repo, nothing pushed, no spending, nobody contacted.

- App: FastAPI + SQLAlchemy 2 + Alembic + Jinja2, SQLite FTS5 (Postgres-portable schema). Run commands in `README.md` (dev server port 4320 range).
- Data: OCDS ingestion pipeline (idempotent, provenance, quality capture) tested on a synthetic fixture only. **No real data loaded.**
- Indicators I1-I8 with documented methodology, golden tests, reproducible runs. Analytics always carry coverage.
- Tests: 477 passed (13 Playwright e2e). Line coverage 97% overall / 97% critical modules. ruff, mypy (src), bandit, pip-audit clean (see `docs/SECURITY.md`, `docs/COVERAGE.md`).
- Acceptance: `docs/ACCEPTANCE-REPORT.md` (several items Partial; honest).
- **Outstanding external dependencies:** (1) PPRA written confirmation of reuse rights - licence is undeclared; commercial features stay off (`TL_COMMERCIAL_EXPORTS=false`); (2) legal review of indicator publication and Data Protection Act position; (3) a real registry file to validate the normaliser; (4) staging host with Docker/Postgres (Dockerfile, compose, CI written but never executed).
- Not production-ready.
