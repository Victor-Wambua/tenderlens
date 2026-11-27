# TenderLens — Screen Specifications

Each screen lists purpose, data, key elements, states, validation/permissions and acceptance criteria. Implemented in `prototype/` (route in brackets). All screens show the synthetic banner; real build replaces it with data-class chips per record.

## Public
**Home [#/]** — search-first hero; coverage banner; four stat tiles (counts from fixture); closing-soon list; entry cards (map, indicators, suppliers). States: normal only. AC: search routes to results pre-filtered.
**Tenders [#/tenders]** — filters: text, sector, county, entity, category, method, status, closing within, value min/max, sort. URL holds state. Results: cards with ID, status chip, title, entity, county, sector, category, method, estimate or “Not published”, closing text. Pager 8/page. Actions: Save search (needs sign-in), Export CSV (dialog with locked provenance/coverage options). States: loading, empty (no data), no-match (recovery), error (retry). AC: value filter discloses tenders excluded for missing estimates.
**Tender detail [#/tender/:id]** — facts, award link, documents note, provenance, Track, Add to collection, “we do not submit bids” card, Report an error link.
**Contracts [#/contracts] / detail [#/contract/:id]** — table (cards on mobile) with current value, variation %, indicator count; detail: facts, history timeline, indicator cards, add-to-collection, report-error. AC: missing fields show “Not published”; each indicator has rule, confidence, limits, methodology, supporting records, not-an-allegation label.
**Suppliers / profile [#/suppliers, #/supplier/:id]** — tabs Overview, Contracts, Entities, Indicators, Sources; standing caution that frequency ≠ misconduct; compare and collection actions.
**Entities / profile** — publication completeness bar with 75% reference, awards by supplier, indicators (I7, I2 for the entity), tenders.
**Analytics [#/analytics]** — coverage banner, FY selector (changes coverage), KPI tiles labelled “recorded”, six chart cards with table toggle, county tile map (value or coverage), detail panel. AC: no figure appears without coverage context.
**Project map [#/map, #/project/:id]** — schematic outline, markers (diamond = documented; dashed ring = citizen observation; tick = official inspection), filters, project panel with three visually distinct evidence blocks, contribute action, accessible list below. AC: citizen observations never styled as official.
**Indicators [#/indicators, #/indicator/:id]** — eight definitions (rule, inputs, threshold, confidence, limits), worked example for I3, live instances. Methodology version and date shown.
**Sources [#/sources]** — source table with data class, access reality, licence status, product status; coverage definition.
**Opportunities [#/opportunities]** — profile filters, matching open tenders, email alert (validated).
**Corrections [#/corrections]** — validated form (record, kind, description, optional evidence file, email); success screen explains next steps.
**About, Pricing** — disclaimer, corrections policy, personal-data stance (no compliance claim); simulated plans.
**Sign in / Two-step / Sign up** — validation, error summary, TOTP code step (prototype code 123456), return-to target, terms checkbox.

## Workspace (signed in)
**Overview [#/w]** — stats, attention list, saved searches, data health, indicator counts, admin queue (admin).
**Advanced search [#/w/search]** — as Tenders plus row selection, bulk add to collection, bulk export.
**Compare [#/w/compare]** — two suppliers side by side; n/a where unpublished; blocks identical selection.
**Saved searches, Collections, Collection detail** — list, delete (confirm), notes, remove item, export items, create report.
**Reports [#/w/reports]** — builder (title, source, sections; coverage and indicator disclaimer locked on), progress, review status; download locked until approval.
**Exports** — log plus new export. **Alerts** — list, mark read, delivery preferences.
**Ingestion** — source banner (live adapter disabled), runs table (status chips), run import with simulated failure option.
**Corrections queue** — decide dialog (decision + reason required) → status + audit entry.
**Field submissions** — moderation queue, approve/reject (reason), submit observation.
**Users and roles (admin)** — table, invite (validated), change role (last-admin guard). **Audit log (admin)** — append-only list. Analyst opening admin pages sees explained 403.
**Profile and security** — tabs: profile, TOTP and sessions, API tokens (simulated), plan; data request dialog.

## Cross-cutting acceptance
Every list: loading/empty/error. Every form: inline + summary errors. Every number: source or fixture label. Every dialog: Esc closes, focus trapped. Verified in `verification-results.md`.
