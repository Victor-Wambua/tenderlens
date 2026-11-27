# Architecture

Modular monolith: one FastAPI process, one relational database, server-rendered pages, a CLI for data operations.

```
 files / CLI fetch ---> ocds.reader --> ocds.schema (validate) --> raw_releases (verbatim JSON + hash + URL + time)
                                                    |                  |
                                                    v                  v
                                         ocds.ingest.normalise --> entities, suppliers, tenders, awards, contracts, amendments
                                                    |                           quality_issues
                                                    v
        indicators.engine (pure, Snapshot in -> Results out) --> indicator_runs / indicator_results (config, hashes, inputs)
        analytics (coverage-aware)  search (FTS5)  exports  reports  corrections (history)
                                                    |
                                  routers: public / auth / workspace / api  -->  Jinja templates + small JS
```

## Layout
`src/tenderlens/` `config.py` env settings; `db.py` engine/session; `models.py` schema; `ocds/` reader, schema, ingest; `indicators/` engine, definitions, `thresholds.json`; `analytics.py`; `search.py`; `corrections.py`; `reports.py`; `exports.py`; `uploads.py`; `security.py`; `fetcher.py`; `cli.py`; `routers/`; `templates/`; `static/` (design tokens CSS, vendored Leaflet). `migrations/` Alembic. `tests/` (unit, integration, authz matrix, security, e2e). `data/fixtures/` synthetic OCDS.

## Key design choices
- **Provenance first.** Raw releases are immutable; normalised rows can always be rebuilt from them. Idempotency key = (ocid, release id, content hash).
- **Pure indicator engine.** `compute(Snapshot, reference_date, config) -> [Result]` has no database access, so golden tests use hand-computed fixtures and runs are reproducible.
- **Evidence on links.** `awards.link_method/confidence/evidence/locked`.
- **Coverage is not optional.** `analytics.compute` always returns the coverage block; templates render it before any figure; tests assert it.
- **Citizen vs official** are different tables (`observations`, `inspections`) and different template blocks with different styling and labels. Observations are public only after moderation.
- **Auth.** Server-side signed session cookie (httponly, SameSite=Lax, optional Secure), argon2id passwords, TOTP (seed Fernet-encrypted at rest) mandatory for analyst/moderator/admin, lockout after 5 failures, CSRF token on every state-changing request (form field or `X-CSRF-Token`), per-capability RBAC dependencies (`security.CAPS`), CSP without inline script/style.
- **Portable schema.** No SQLite-only types except the FTS5 virtual table (created lazily; Postgres falls back to ILIKE; a Postgres full-text implementation is future work). Money in BigInteger minor units.
- **Server rendering + progressive enhancement.** Charts are SVG with a "view as table" alternative; filters work without JS; JS is limited to theme toggle, filter sheet, dialogs and the Leaflet map.

## Deviations from the recommended stack
None. Deviations from the design are listed in `DESIGN-FIDELITY.md` and `DECISIONS.md` (D5 I7 definition, D4 map).

## Runtime topology (staging)
Reverse proxy (TLS) -> uvicorn (1+ workers) -> Postgres; uploads on a volume. Rate limiting is in-process (single instance); with several workers or instances move it to the proxy or a shared store (see SECURITY).
