# Real app vs approved design

Screenshots of the running app (synthetic data) are in `docs/screenshots/` (`tools/capture_screenshots.py` regenerates them): 33 images - desktop light for public and workspace screens, dark for home/contract/analytics/supplier, mobile (390 px) for home, tenders, contract, analytics, map, supplier. Design references: `design/hifi/img/`. Compared by eye on the pairs viewed (home, tenders, contract, analytics, map, mobile contract); not every screen pair was compared.

## Faithfully carried over
Tokens (the generated `design-tokens.css`, light and dark), paper background, serif headings, mono IDs/figures, double-rule masthead, synthetic banner, coverage banner, record cards with left rule, chips (official/indicator/citizen/synthetic), indicator card (amber, confidence squares, "why you see this", dashed not-an-allegation label), provenance footer, timeline with square amendments and a dashed "completion not published" gap, tables that become labelled cards on phones, bottom navigation on phones, filter bottom sheet below 1000 px, skip link, focus rings, native dialogs, workspace sidebar. Amber for indicators/coverage, plum for citizen observations, teal for official records.

## Differences (deliberate or open)
| Design | Build | Why |
|---|---|---|
| Column chart by month, sector bars with value labels and tracks | Horizontal SVG bars (entity, supplier, sector, method, quarter) plus "View as table" | simpler server-rendered SVG; same information and table alternative |
| "Create account" and "Sign in" both in masthead | Same (phone shows Create account only) | matches after final fix |
| Prototype panel, simulated TOTP code, "Simulated" labels | Removed; real TOTP | the build is not a prototype |
| County cartogram with detail panel | Cartogram with title/aria text; tiles link to the filtered tender list; no side detail panel | accessible link instead of panel |
| Schematic Kenya outline on the map | Leaflet markers with no base map by default | no licensed boundaries; privacy default (D4) |
| Compare, collections, reports, ingestion, users, audit screens | Implemented; layouts simplified (no bulk-select checkboxes on the result list, no per-row selection export) | scope |
| Alerts with delivery preferences | Alerts stored; no delivery | no mail integration |
| Report builder with progress indicator and section toggles | Report built at once from a collection; sections locked on | simpler; locked sections as designed |
| Publication-date filter was missing in the design | Added (from/to) | design review gap closed |
| Export dialog with locked options | Export buttons; provenance/coverage/licence are always on, not optional | stricter than design |
| Analytics figures were invented in the prototype | Computed from data; synthetic outlier dominates value bars | by design: shows why outliers are flagged |
Accessibility beyond the design phase: automated contrast results were not re-run on the build (same tokens); keyboard path and console cleanliness are checked in e2e; no screen-reader testing.

| Indicators public on contract/supplier/entity pages | Hidden from non-verified users by default (D11); screenshots `verified-*` show the verified view | coordinator decision |
