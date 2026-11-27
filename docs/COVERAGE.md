# Test coverage

Measured with `pytest --cov=tenderlens` (line coverage, coverage.py) on the full suite including the Playwright e2e tests: **477 tests passed**.

| Scope | Statements | Missed | Line coverage |
|---|---|---|---|
| **Overall** (`src/tenderlens`, 31 files) | 2,803 | 96 | **97%** |
| **Critical business rules** (defined below) | 1,251 | 40 | **97%** |

Critical modules (logic where a defect would produce wrong, unsafe or unattributable output): `ocds/reader.py` 100%, `ocds/schema.py` 100%, `ocds/ingest.py` 95%, `indicators/engine.py` 99%, `indicators/definitions.py` 100%, `analytics.py` 99%, `corrections.py` 100%, `security.py` 96%, `uploads.py` 98%, `exports.py` 97%, `fetcher.py` 98%, `search.py` 97%, `reports.py` 80%.
Command: `uv run coverage report --include="*/ocds/*,*/indicators/*,*/analytics.py,*/corrections.py,*/security.py,*/uploads.py,*/exports.py,*/fetcher.py,*/search.py,*/reports.py"`.

Caveats: line coverage only (no branch coverage); percentages do not show assertion quality. Not covered: a few defensive branches in ingest (e.g. awards without id, orphan contracts, invalid-date branches), report resolution for entity/supplier items in some paths, API error branches for contract/supplier 404, Postgres code paths (the Postgres dialect was never run).

## Test inventory
| File | Tests | What it proves |
|---|---|---|
| `test_ocds_ingest.py` | 12 | exact counts, idempotent re-ingest, provenance (URL, time, hash, original JSON), changed release updates, invalid input recorded, failure leaves data untouched, package + gzip formats, quality issues, amendments from history, link evidence, manual link/correction survive re-ingest |
| `test_indicators_golden.py` | 21 | hand-computed fixtures for I1-I8 incl. exact boundaries, confidence levels, reproducibility (stored config, hashes, verify, fingerprint change detection), demo-data instances |
| `test_analytics_search.py` | 20 | coverage block always present, KPIs vs hand calculation, FY filters, empty DB, snapshot reproduces, every filter, FTS, injection strings, sort/pagination, value-filter disclosure |
| `test_authz_matrix.py` | 300 | 6 roles x 34 GETs, 3 exports, 11 POSTs, full-export gate, MFA gating, IDOR, API keys |
| `test_auth.py` | 14 | hashing, signup validation, lockout, rate limit, TOTP step, enrolment, open-redirect, session reset, cookie flags |
| `test_security.py` | 56 | CSRF, reflected/stored XSS, headers, no inline script/style, SQLi, CSV injection, export provenance, upload abuse, EXIF/GPS stripping, moderation visibility, rate limits |
| `test_workflows.py` | 24 | journey at HTTP level, saved searches, collections, report lifecycle and frozen snapshot, corrections (accept/reject/relink/history/audit), citizen vs official separation, compare, opportunities, alerts, admin guards, ingestion upload + licence gate, required labels, API, indicators hidden from anonymous/unverified users, visible to verified roles, `TL_PUBLIC_INDICATORS` flag |
| `test_cli_fetcher_migrations.py` | 12 | fetcher guards (terms, https, robots, rate limit, conditional GET, errors, size cap), CLI commands, Alembic head equals models |
| `test_extra_coverage.py` | 5 | reader formats, correction validation branches, API errors |
| `e2e/test_journeys.py` | 13 | Playwright: search -> tender -> contract -> indicator explanation -> supplier -> collection -> CSV download; citizen observation + moderation; corrections; keyboard/skip link/theme/console errors; 9 mobile pages without horizontal scroll |

Not tested: Postgres, real PPRA data, email, concurrent writers, performance at 260k tenders, screen readers.
