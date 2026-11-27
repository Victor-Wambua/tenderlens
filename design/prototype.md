# TenderLens — Interactive Prototype

**Simulated — design prototype.** Vanilla HTML/CSS/JS, no CDN, no network calls, all data synthetic (`prototype/data.js`).

## Open it
```
cd <studio-root>/tenderlens
node tools/serve.mjs design 4320
# then open http://localhost:4320/prototype/   (gallery: /hifi/ , wireframes: /wireframes/)
```
`design/prototype/index.html` also works from the file system.

## Prototype controls (bottom-right “Prototype” button)
Signed-in role (signed out / analyst / admin), data state for list screens (normal, loading, empty, error), theme, reset. Sign-in form works too: any email + 8-character password, code 123456; an email containing “admin” gets the admin role.

## What works
Navigation and menus; tender search with live filters, URL state, chips, pagination, empty/no-match/loading/error; save search, track tender, collections, bulk actions; real CSV/JSON download of synthetic rows; contract timeline; indicators computed from the fixture by the same rules shown in the methodology pages (reproducible); supplier tabs; analytics with FY switch, chart/table toggles, tile map; project map with filters and moderation round trip (approving an observation makes it public); corrections form and decision queue; report builder with progress and review status; ingestion runs incl. simulated failure; users/roles/audit; settings; role-based 403.

## What is simulated
Everything server-side: email, alerts, file upload, report PDF, TOTP, ingestion, registry checks, billing. No live data source is contacted.

## Data labelling
Fixture: 40 tenders, 24 contracts, 10 entities, 10 suppliers, 10 projects, class “Synthetic test data”, dataset id `SYNTH-OCDS-FIXTURE-2026-11`. Analytics figures are a separate synthetic aggregate and say so.

## Verification
`node tools/verify.mjs` → `verification-results.md`; screenshots in `screenshots/`.
