# Acceptance report

Scored against (A) the product spec's acceptance list and MVP success list, (B) the functional areas A-I, and (C) the universal studio list. Scores: **Met**, **Partial**, **Not met**. Evidence refers to files and tests in this repository. The application has **not** been run against real data, deployed or load-tested. **This is not a claim of production readiness.**

Test run (this build): 477 passed (464 unit/integration/security + 13 Playwright e2e); line coverage 97% overall, 97% on critical modules (`docs/COVERAGE.md`); ruff clean; mypy (src) clean; bandit 0 issues; pip-audit no known vulnerabilities.

## A. Product acceptance list ("Acceptable when")
| # | Criterion | Score | Evidence / gap |
|---|---|---|---|
| 1 | Ingest at least one verified/authorised dataset | **Partial** | The pipeline ingests OCDS releases end to end (`test_ocds_ingest.py`) but only the **synthetic** fixture was loaded. No verified/authorised real dataset: PPRA licence undeclared, no live fetch done (DECISIONS D1, D2). |
| 2 | Store original source references | **Met** | `raw_releases` keeps verbatim JSON, source URL, retrieval time, hash; run file hash (`test_provenance_preserved`). |
| 3 | Normalise records | **Met** (on OCDS-shaped data) | tenders, awards, contracts, amendments, suppliers, entities (exact counts tested). Real-file shape unverified (KNOWN-LIMITATIONS 1). |
| 4 | Search tenders + awards | **Met** | FTS over title, description, entity, supplier names, OCID; all filters; award values and suppliers shown and searchable through tenders, contracts and supplier pages. No award-only search page. |
| 5 | Link tender/award/supplier with evidence | **Met** | `link_method/confidence/evidence/locked`; shown in UI/API; manual correction path (`test_manual_relink...`). |
| 6 | Contract history | **Met** | Contract page timeline (`test_journey...`, e2e). |
| 7 | Track amendments where available | **Met** | Derived from published release history; absence is stated, never invented (D6). |
| 8 | Explainable risk indicators | **Met** (shown to verified roles only by default, D11) | I1-I8 with rule, threshold, confidence, inputs, supporting records, date, disclaimer; golden tests. |
| 9 | Downloadable reports | **Met** | CSV/JSON exports; source-linked HTML report, printable/PDF via browser after approval. No server PDF. |
| 10 | Disclose missing data | **Met** | "Not published" everywhere, value-filter exclusion count, coverage banner, quality report, I1/I7. |
| 11 | Preserve provenance | **Met** | as #2, plus data class and licence chip on records and exports. |
| 12 | Allow corrections/updates | **Met** | public form, moderator decision with reason, change history, audit, re-ingest-safe (`test_workflows.py`). |

## B. MVP success list
| Item | Score | Evidence / gap |
|---|---|---|
| Functional search | **Met** | `test_analytics_search.py`, e2e |
| Verified source-linked records | **Partial** | source-linked: yes. "Verified" real records: none loaded. |
| Supplier + entity profiles | **Met** | `/suppliers/{id}`, `/entities/{id}`; only published facts; caution text. No registry data (not open). |
| Contract analytics | **Met** | `/analytics` with coverage, FY compare |
| Transparent risk methodology | **Met** | `/indicators`, `docs/METHODOLOGY.md` |
| Working map | **Partial** | Leaflet markers + county cartogram work; no base map or boundaries by default (D4). |
| Export | **Met** | CSV/JSON with provenance, licence, coverage; gated commercial export |
| Automated ingestion tests | **Met** | 12 ingest tests + fetcher/CLI tests |
| Reproducible calculations | **Met** | stored config/inputs/hashes; recompute-and-match tests for indicators and analytics |

## C. Functional areas
| Area | Score | Note |
|---|---|---|
| A Data collection | **Partial** | OCDS adapter + guarded fetch CLI + manual document import; no live source operating; other sources documented only |
| B Tender discovery (entity, county, sector, category, publication date, closing date, value, method, status) | **Met** | closing date filter is "closing within N days" for active tenders |
| C Contract intelligence | **Met** | awards, values, dates, entities, amendments, extensions, completion where documented |
| D Contractor profiles | **Partial** | awards, entities, contract history, amendments, indicators, sources; no "registered company details" or "official compliance info" because no open source was available |
| E Risk indicators | **Met** | all 8 incl. unusual pricing and incomplete reporting (I7 definition adapted, D5) |
| F Project monitoring | **Partial** | field submissions, moderation, photo validation + EXIF strip, official vs citizen separation done; contributor vetting is manual (admin grants role); no base map |
| G Analytics | **Met** | recorded value, by entity/supplier/county/sector/method, trends, variations, completeness; never national totals; coverage always shown |
| H Journalist/researcher tools | **Met** | advanced filters, export, saved searches, evidence collections, reports, compare, FY comparison |
| I Supplier opportunities | **Met** | `/opportunities`, alerts stored (no delivery), explicit no-bidding statements |
| Corrections and updates | **Met** | see A12 |
| Commercial model | **Partial** | plan in PILOT.md; export gating flag; no billing/plans by design until PPRA confirmation |

## D. Universal list
| Criterion | Score | Evidence / gap |
|---|---|---|
| Critical journeys work | **Met** | 13 Playwright tests: search->tender->contract->indicators->supplier->collection->export; citizen observation + moderation; corrections; mobile layouts |
| Data persists | **Met** | SQLite via SQLAlchemy; Alembic head verified on SQLite; Postgres not run |
| Business logic tested | **Met** | golden indicator tests, ingest, analytics, corrections; critical coverage 97% |
| Authn + authz work | **Met** | 300-case role matrix, MFA, lockout, IDOR tests |
| Critical data protected | **Partial** | argon2, encrypted TOTP seeds, CSRF, CSP, upload hardening; no at-rest DB encryption, in-process rate limit, no TLS here (SECURITY residual risks) |
| Error handling | **Met** | custom 403/404/422/429/500 pages and JSON errors; failed ingest leaves data untouched |
| Reports from actual data | **Met** (caveat) | all reports/analytics computed from database records; those records are synthetic |
| APIs documented | **Met** | OpenAPI at `/api/openapi.json`, `docs/openapi.json`, `docs/API.md` |
| Tests executed | **Met** | counts above, executed here |
| No unresolved critical security issues | **Met** (scoped) | none found by the checks listed in SECURITY.md; no external pen test performed |
| Deployable to staging | **Partial** | local run verified; Dockerfile/compose/Procfile/CI written but **not built or run** |
| Docs complete | **Met** | README, ARCHITECTURE, DATA-SOURCES, METHODOLOGY, SECURITY, API, DEPLOYMENT, PILOT, USER-GUIDE, KNOWN-LIMITATIONS, DECISIONS, COVERAGE, DESIGN-FIDELITY |
| Known limitations disclosed | **Met** | KNOWN-LIMITATIONS.md |
| Pilot plan exists | **Met** | PILOT.md (plan only) |
| Business + impact metrics defined | **Met** | PILOT.md sections 4, 7, 8 (definitions; nothing measured) |

## Outstanding external dependencies
1. **PPRA written confirmation of reuse rights** (founder/legal; nobody contacted by this build). Gates real-data use beyond research, any redistribution, and all commercial tiers (`TL_COMMERCIAL_EXPORTS` stays off).
2. Legal opinion on publishing indicators next to supplier names, and on the Data Protection Act 2019.
3. A real registry file to validate the normaliser against (after #1).
4. Staging host with Docker/Postgres to execute the deployment artefacts; email provider for alerts and account recovery; a licensed boundary dataset and a map tile agreement if a base map is wanted.
