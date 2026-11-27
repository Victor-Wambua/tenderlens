# Decisions

Each entry: decision, reason, consequence. Newest decisions at the bottom.

## D1. Data access: OCDS pipeline first, no live scraping (binding)
The design research found one documented bulk route for Kenyan procurement data: PPRA's OCDS data republished by the Open Contracting Data Registry (https://data.open-contracting.org/en/publication/147). The registry states **"The publisher has not declared a license"** and lists quality caveats (empty `awards` / `contracts` arrays, extreme outliers, invalid supplier identifier scheme, no buyer identifier scheme).
Therefore:
- The build ships a complete OCDS ingestion pipeline (`src/tenderlens/ocds/`) and is tested **offline** on a small OCDS-shaped fixture authored for this project and labelled synthetic (`data/fixtures/`).
- Live fetching exists only as the CLI command `tenderlens fetch-registry` (`src/tenderlens/fetcher.py`). It refuses to run without `--i-have-reviewed-terms`, only accepts https, checks `robots.txt`, uses a descriptive User-Agent, waits a minimum interval, uses conditional GET and an on-disk cache, caps size, and never ingests automatically. The web app never fetches anything.
- **No live fetch was made during this build.** The shape of real PPRA releases is therefore still unverified (see KNOWN-LIMITATIONS).
- Other sources (Auditor-General and Controller of Budget PDFs, e-GP, Makueni) are documented adapters or a manual-import interface (`tenderlens import-documents`), not claimed live. See `DATA-SOURCES.md`.

## D2. Licence flag and commercial gating (binding)
- Every source record shows the licence status. PPRA-derived records carry the literal text **"licence status: undeclared - reuse rights to be confirmed with PPRA"** (footer on every page, sources page, tender/contract provenance footers, export headers and API `meta`).
- Paid-tier / commercial export features (full-dataset export `GET /api/v1/export/full.json`) sit behind `TL_COMMERCIAL_EXPORTS`, default **off**, enforced server-side for every role including admin (tested). Research exports (<= 5,000 rows, provenance and licence columns mandatory) remain available to analysts.
- **OUTSTANDING EXTERNAL DEPENDENCY:** the founder/legal must obtain written PPRA confirmation of reuse rights (and, separately, for commercial tiers). Nobody at PPRA was contacted by this build. Until then: no commercial use, no redistribution, no paid plans.

## D3. Stack
Python 3.12 (uv), FastAPI, SQLAlchemy 2 + Alembic, Jinja2 server-rendered UI, small vanilla JS (no CDN, no build step), SQLite for dev/test (FTS5 search) with a Postgres-portable schema (BigInteger money, JSON columns). Followed the recommendation without deviation. Leaflet 1.9.4 is vendored under `static/vendor/leaflet` (BSD-2, licence file included).

## D4. Map without third-party tiles
Tile providers are OFF by default (`TL_MAP_TILE_URL` empty) so visitors' browsers make no third-party requests. The map shows project markers by coordinates plus the design's tile cartogram of counties. No boundary geometry is shipped (the design review noted a licensed boundary dataset is a build decision; none was licensed). If a tile provider is configured its attribution is mandatory.

## D5. I7 uses field completeness, not "expected notices"
The design defined I7 as published / expected notices. Expected notices come from annual procurement plans, which are not available. I7 therefore measures **field completeness of the published tender records** (method, publication date, closing date, estimate, and an award for tenders marked complete) with a 75% reference and a 5-tender minimum. The wording on screen says so ("measures how complete the published records are, not how many notices an entity should have published").

## D6. Amendments are derived from release history
OCDS 1.1 does not give a flat list of variations. A variation is recorded when the contract value changes between successive releases; an extension when the end date changes; the publisher's amendment `rationale` is kept. If the registry only provides a compiled (latest) release, no history exists and none is invented. Original value = first published contract value.

## D7. Links carry explicit evidence
Tender<->award is by shared OCID (high). Award<->supplier is by party identifier (high) or exact normalised name (medium, because names collide). Fuzzy matching is deliberately not done. A moderator can correct a link; the manual link is locked (survives re-ingest), set to high confidence, with the reason as evidence.

## D8. Corrections survive re-ingestion
Accepted tender-field corrections are re-applied after each re-normalisation from `record_history`; manual award links are locked. Every change stores old value, new value, reason, actor, correction id.

## D9. Reports are frozen snapshots behind an editorial gate
A report is built from an evidence collection with coverage, source/licence status and the indicator disclaimer locked on. It is a snapshot; "final" printing is offered only after a moderator approves with a reason.

## D11. Indicators are visible only to verified accounts by default (coordinator decision)
Risk indicators I1-I8 (results, counts, instances, API output) are shown only to signed-in verified roles (analyst, moderator, admin). Everyone else sees the published records, history and coverage statement plus a note "Indicators exist for verified users"; the methodology pages stay public. `TL_PUBLIC_INDICATORS` (default `false`) can open them publicly after legal review. Registered `user` and `contributor` accounts are not verified. A formal verification process for journalists (beyond an admin granting the analyst role) is not built.

## D10. Things deliberately not built
Email delivery (alerts are stored, matches listed in the UI); QR code for TOTP (secret and URI are shown); payments/billing; server-side PDF (browser print to PDF from the printable HTML); Swahili; a verified field-contributor onboarding process (role is granted by an admin).
