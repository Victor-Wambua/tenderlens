# TenderLens — Design Review against Requirements

## Coverage of the product spec
| Spec requirement | Design status |
|---|---|
| A Data collection / provenance | Sources page, ingestion monitor, provenance footer on every record, data-class chips; real-source access reality in the brief. Designed, not built. |
| B Tender discovery filters (entity, county, sector, category, date, closing, value, method, status) | Done in prototype, except a publication-date *range* filter (only sort by newest). |
| C Contract intelligence (awards, values, amendments, extensions, completion) | Done: contract page, timeline, variations, extensions, completion or its absence. |
| D Contractor profiles, no inference of misconduct | Done: tabs plus standing caution; no ownership graph or director linking by design. |
| E Transparent indicators | Done: 8 methodologies with rule, inputs, threshold, confidence, limits; computed from fixture; “not an allegation” everywhere; I4 (unusual pricing) is specified but has no fixture instance. |
| F Project monitoring | Done: map, official vs citizen separation, contribution form, moderation. Schematic outline only; real tiles/geometry are a build decision. |
| G Analytics with coverage limits | Done: banner, “recorded” wording, hatching, FY switch. Figures are a synthetic aggregate. |
| H Journalist/researcher tools | Done: advanced search, compare, saved searches, collections, reports with review, exports with manifest. “Historical comparison” is only a report option checkbox. |
| I Supplier opportunities, no bidding | Done: Opportunities page, tender page statement. |
| Corrections and updates | Done: public form, decision queue, audit trail. |
| Studio: identity, mobile, states, a11y | Done as documented; see gaps. |

## Honest gaps
1. No usability testing; personas and journeys are hypotheses.
2. The Kenya outline is a rough schematic polygon (not survey-accurate) and the county tile map is a cartogram; a licensed boundary dataset is needed for the build.
3. Analytics figures are invented synthetic aggregates; the fixture lists (40 tenders) do not reconcile to them and the UI says so.
4. Live data format is unverified: the PPIP OCDS schema was not inspected, and PPRA declares no licence. Phase B must start by confirming terms and sampling the registry files.
5. Accessibility: automated and scripted checks only; no screen-reader or assistive-technology testing; Swahili not designed.
6. Defamation, Data Protection Act and source-terms points in the brief are not legal advice; counsel review is required.
7. Prototype authentication, TOTP, uploads, email, PDF reports and billing are simulated.
8. Chart colours were checked for contrast, not for colour-vision-deficiency simulation (non-colour cues are present).
9. Dark theme was visually checked on three desktop screens and contrast-checked on twelve; not every mobile dark screen was inspected by eye.
10. Wireframes are generated from block descriptions; they are low-fi but not hand-annotated per interaction.

## Open questions (for Phase B)
- Will PPRA grant written reuse permission (and for commercial tiers)? This gates the live adapter and the paid plans.
- Does the product publish indicators on named suppliers publicly from day one, or only to verified accounts until legal review is complete? Design currently shows them publicly with safeguards.

## Verification summary
60 of 60 scripted checks passed (`verification-results.md`) with no console errors or warnings; computed token contrast all pass (`contrast-results.md`). Defects found by the script and fixed: header overflow on phones when signed in, chips overflowing on the map panel, focus stolen from the skip link on first load, small footer targets, two-column pages not stacking on phones, two failing token pairs, duplicate tile abbreviations, hatch readability.
