# Data sources: what is live, accessible or not

Research was done in the design phase on 27 Nov 2026 (see `design/product-brief.md`). **Nothing below was fetched during the build.** "Live" in this table means the product runs on it today; only the synthetic fixture qualifies.

| Source | Class | Access reality (as researched) | Licence status | Product status |
|---|---|---|---|---|
| Synthetic OCDS fixture (`data/fixtures/synthetic-ocds-releases.jsonl`, package variant) | synthetic test data | Local file, authored for this project. 46 tenders, 116 releases, fictional entities, suppliers and amounts | not applicable (fictional) | **Live** for tests and demonstration, always banner-labelled |
| PPRA OCDS via Open Contracting Data Registry (publication 147) | officially published | Documented gzipped JSON Lines per year; registry lists known quality issues; updates monthly at the registry | **undeclared - reuse rights to be confirmed with PPRA** | Adapter: `tenderlens fetch-registry` then `tenderlens ingest`; **off by default, not exercised against real data** |
| PPIP portal (tenders.go.ke) | officially published | Public pages reachable, robots allow; `/ocds` is a client-rendered page; no terms text found; no undocumented endpoint was probed | no terms or licence text found | Not integrated |
| e-GP (National Treasury) | officially published | Rollout/OCDS export reported by secondary sources; not verified | unknown | Not claimed live |
| Auditor-General audit reports | officially published | Public PDFs, unstructured | public documents; reuse terms not reviewed | Manual import: `tenderlens import-documents` (citation, page reference, excerpt); never auto-linked to suppliers |
| Controller of Budget reviews | officially published | PDF only; not verified | not reviewed | Manual import only |
| Makueni County open contracting portal | officially published | Reported to offer Excel/OCDS JSON; not verified | not reviewed | Not integrated |
| Citizen/field observations | user-submitted | Submitted in-app by field contributors; moderated | user-submitted | Live, labelled "Citizen observation - not an official finding" |

## Pipeline contract (what an adapter must provide)
An OCDS release package (`.json`), JSON Lines of releases or packages (`.jsonl`), or gzip of either. Required per release: `ocid`, `id`, `date`, `tag`. Everything else is optional and its absence is recorded, not guessed.

## What is stored per release
Original JSON (`raw_releases.body`), source URL, retrieval timestamp, canonical SHA-256 content hash, ingest run (file name, file hash). Normalised tables reference the raw release they came from.

## Known quality issues captured (`quality_issues`, shown on /sources)
`PARSE_ERROR`, `SCHEMA_ERROR` (record rejected, counted), `EMPTY_AWARDS` (tender complete but no awards), `EMPTY_CONTRACTS`, `MISSING_TENDER_VALUE`, `MISSING_AWARD_VALUE`, `MISSING_BUYER`, `MISSING_BUYER_ID`, `INVALID_SUPPLIER_SCHEME`, `AWARD_WITHOUT_SUPPLIER`, `ORPHAN_CONTRACT`, `INVALID_DATE`, `CURRENCY_NOT_KES`, `OUTLIER_VALUE` (> 50x dataset median; retained, flagged).

## Before real data is loaded (checklist)
1. Written PPRA confirmation of reuse rights (and a separate answer for commercial use).
2. Download one registry file via the CLI with `--i-have-reviewed-terms`; inspect it; extend the normaliser to the real shape (the sample shape is OCDS 1.1 from the standard, not from PPRA files).
3. Check the licence flag text and the registry caveats still match the registry page.
4. Legal review of publishing indicators on named suppliers (see KNOWN-LIMITATIONS).
