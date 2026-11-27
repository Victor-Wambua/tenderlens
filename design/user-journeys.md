# TenderLens — User Journeys

Personas are hypotheses from the brief, not interview findings. All names are fictional.

| Persona | Goal | Context |
|---|---|---|
| Amina, investigative journalist | Find whether repeated awards or large variations deserve a story, and cite them safely | Desktop, deadline-driven, needs sources and legal care |
| Brian, civil-society analyst | Track a sector, export datasets, compare suppliers over time | Desktop, long sessions |
| Wanjiru, SME owner | Find tenders she can bid for, before they close | Phone, patchy data, low time |
| Otieno, citizen | See what is being built near him and whether it matches the record | Phone, may contribute observations |
| Dr Njoroge, researcher | Reproducible figures with coverage stated | Desktop, cites methodology |
| Faith, admin/editor | Keep data trustworthy: ingestion, corrections, moderation, roles | Desktop; mobile for urgent approvals |

## J1 Find a tender to bid for (Wanjiru, mobile)
1. Opens home, types “solar pumps” (or uses Opportunities). 2. Results cards show entity, county, value or “Not published”, countdown. 3. Opens tender: facts, closing date, source link, clear statement that TenderLens does not submit bids. 4. Taps Track this tender (toast confirms). 5. Creates an email alert (validated). 
Failure paths: no matches → empty state with widen-filter advice; data error → error state with retry; tender closes → status chip changes to Closed.

## J2 Investigate a contract (Amina)
Search → contract page → reads facts → timeline shows two variations, two extensions, no completion record → indicator cards (each: rule, confidence, limits, “not an allegation”) → Add to evidence collection with a note → Report an error if a value looks wrong → Create report from collection (coverage and disclaimer sections locked on) → report goes to editor/legal review → download unlocks after approval.
Success measure: she can state, in her own words, why each indicator is shown and what it does not mean.

## J3 Compare suppliers and export (Brian)
Supplier profile → Compare → table of facts (n/a where unpublished) → Advanced search → select tenders → Export: provenance and coverage always on, reuse-terms notice → CSV downloaded; export logged.

## J4 Read analytics responsibly (Njoroge)
Analytics → coverage banner (59% of expected entities reported, synthetic) → switches FY (banner updates) → toggles chart to table → county tile map, hatched tiles flag low coverage → cites methodology.

## J5 Contribute a field observation (Otieno)
Map → project → panel separates official status, official inspection, citizen observations → Contribute (sign-in needed) → validated form with consent and photo guidance → “submitted for review”; appears publicly only after moderator approval, labelled “Citizen observation — not an official finding”.

## J6 Run the data pipeline and corrections (Faith)
Ingestion monitor → run import (fixture) → success or simulated failure with “existing data untouched” → Corrections queue → decide with required reason → audit log entry → Users: invite, change role (last admin protected) → Field submissions: approve/reject (reason required).

## J7 Sign in with two-step verification
Sign in (validation) → TOTP step (wrong code error) → lands on original target; analyst opening an admin page sees an explained 403 state.

## Emotional design notes
Calm, evidential tone; no red for indicators (amber, labelled), red reserved for errors and urgent closing dates; wording never implies guilt.
