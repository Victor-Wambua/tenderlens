# Known limitations (honest list)

## Data
1. **No real data has been loaded.** The only dataset is a synthetic fixture. The normaliser follows the OCDS 1.1 standard; real PPRA/registry files may differ (identifier schemes, amendment structure, items classification, county location) and will need adjustment. This is the largest technical risk.
2. **PPRA licence is undeclared.** Reuse rights unconfirmed; commercial features are off. Outstanding external dependency (founder/legal).
3. Sector comes from item classification text; county from the buyer's address region. Both may be missing in real data; counts of records without a county are disclosed.
4. Amendment history exists only if the source publishes successive releases. A compiled-only feed shows no amendments, which must not be read as "no amendments".
5. Supplier identity is by published identifier or exact normalised name; no registry (BRS/KRA) data, ownership, directors or compliance status is included (not available as open data and out of scope by design).
6. I7 measures field completeness, not missing notices (no procurement-plan data).
7. Outliers are kept and flagged; analytics value tiles can be dominated by them (visible in the synthetic demo by design).

## Product
8. No email delivery; alerts are stored and matches appear on screen.
9. Search is SQLite FTS5 only. On Postgres it falls back to substring matching (slower, no stemming) until a native full-text implementation is written.
10. The map has no base map and no county boundaries by default (privacy and licensing). Markers plus a cartogram are used.
11. Reports print through the browser; there is no server-side PDF.
12. "Historical comparison" is a comparison of two financial years in analytics; there is no time-series of a saved search's results.
13. No Swahili; no screen-reader test with real assistive technology; accessibility was checked by markup review, keyboard use in the e2e run and the design phase's contrast results only.
14. The field-contributor role is granted by an admin; there is no identity proofing or training workflow. Photos are re-encoded, but faces are not blurred automatically.
15. Sign-up has no email verification and there is no password reset.
16. Rate limits are per process and in memory.

## Legal and ethical (not legal advice)
17. Showing indicators next to named suppliers carries defamation risk. Mitigations are in the UI (wording, rule, limits, confidence, date, corrections), but counsel review and an editorial policy are required before public launch. Decision D11: indicators are visible only to verified roles by default (`TL_PUBLIC_INDICATORS=false`); they can be opened after legal review. "Verified" currently means a role granted by an admin; there is no journalist verification process. Restricting display does not remove the risk once an analyst exports or publishes a finding; the editorial report gate and wording still apply.
18. Data Protection Act 2019: no compliance claim; needs a legal opinion.

## Engineering
19. Not deployed, not load-tested, Docker/Postgres artefacts never executed, CI never run, no external pen test.
20. Coverage numbers are line coverage (no branch coverage measured). mypy is applied to `src` only.
