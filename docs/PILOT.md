# Pilot plan

Status: **plan only.** No pilot has been run, no user has been contacted, no figure below is a result. Pilot start is blocked by two external dependencies: (1) PPRA's written position on reuse of its data, (2) legal review of publishing indicators on named suppliers. Until then pilots may use only synthetic data or data the pilot participant already holds the right to use.

## 1. Pilot guide
**Goal:** learn whether journalists and civil-society analysts can find, understand, cite and safely publish procurement findings faster and more accurately than with their current tools.
**Cohort (hypothesis, to validate):** 6-10 people: 3 journalists, 3 CSO/research analysts, 2 supplier SMEs, 1-2 editors/moderators from a partner organisation. Staging environment, invitation only.
**Duration:** 6 weeks. Week 0 onboarding, weeks 1-5 use, week 6 interviews and decision.
**Scope:** indicator results are visible to pilot analysts/editors only (verified roles); public visitors see records and coverage. Search, contract history, supplier/entity profiles, indicators, analytics with coverage, exports and reports, corrections, (optional) field observations for a named project set.
**Out of scope:** bidding, representing suppliers, publishing indicator-based stories without editorial/legal review.
**Ground rules:** indicators are leads not findings; participants must cite the source record and the coverage statement; every correction request is answered within 3 working days.

## 2. Onboarding
1. Admin creates the account (role analyst / moderator / contributor); the user enrols TOTP at first sign-in.
2. 45-minute walkthrough: tender search, contract page, "Why you see this", coverage banner, exports and licence limits, corrections, report approval.
3. Each participant completes three tasks from `USER-GUIDE.md` (find a tender; explain one indicator in their own words, including what it does not mean; produce a collection and a report draft).
4. Participants sign a short pilot note: research use only, no redistribution of exports, indicators are not allegations.

## 3. Support workflow
Channel: one shared mailbox/chat (to be set up by the founder). Severity: S1 wrong or defamatory-looking record (respond same day, editor reviews, label "correction under review"), S2 broken journey (2 working days), S3 question/feature (weekly triage). Every S1/S2 gets a corrections-queue or issue entry and an audit trail. Weekly 30-minute pilot call.

## 4. Success metrics (targets are proposals to be agreed, not achieved values)
| Metric | Target | Source |
|---|---|---|
| Task success on the three onboarding tasks | >= 80% unaided | observed sessions |
| Participant explains an indicator's meaning and limit correctly | >= 80% | interview rubric |
| Time to find a named tender and its supplier history | median < 3 min | task timing |
| Weekly active pilot users | >= 60% of cohort | audit log (sign-ins) |
| Exports / reports produced per active user | >= 1 per week | `export_logs`, `reports` |
| Corrections submitted and resolved within 3 working days | >= 90% resolved | `corrections` table |
| Records where users report an error (error rate of reviewed records) | tracked, no target | corrections |
| Reports passing editorial review without legal escalation | tracked | report decisions |
| Satisfaction (1-5) | >= 4 average | end survey |

## 5. Feedback collection
In-app "Report an error" for record problems; weekly 5-question form; end-of-pilot interviews (45 min) using the same rubric; a shared log of feature requests tagged by persona. Participant feedback is stored with consent and summarised without names.

## 6. Risk register
| # | Risk | Likelihood | Impact | Mitigation | Owner |
|---|---|---|---|---|---|
| 1 | PPRA refuses or ignores reuse request | medium | critical | pilot on participant-held data / synthetic; pursue other licensed sources; keep commercial flag off | founder |
| 2 | Real data shape differs from the fixture | high | high | ingest one real file in staging first; extend normaliser; keep raw JSON | engineering |
| 3 | Defamation claim over an indicator | low-medium | critical | indicators visible only to verified accounts by default (`TL_PUBLIC_INDICATORS=false`), wording, methodology, corrections, editorial gate, legal review, option to restrict indicators to verified accounts | founder + counsel |
| 4 | Data Protection Act exposure (names in records) | medium | high | minimise personal data, legal opinion, data-subject request path | counsel |
| 5 | Poor data coverage makes analytics misleading | high | high | mandatory coverage banner; never national totals | product |
| 6 | Low adoption / journalists prefer existing tools | medium | high | co-design tasks, measure time-to-answer, pilot with real stories | product |
| 7 | Citizen submissions abused or unsafe | medium | medium | moderation, photo re-encode, guidance, contributor role approval | editors |
| 8 | Single-process rate limits / no email recovery | high | low | known limits; fix before open sign-up | engineering |
| 9 | Moderator capacity bottleneck | medium | medium | SLA, queue counters, backup moderator | pilot partner |

## 7. Business model and commercial plan
Principle (from the product spec): public discovery stays free and accessible.
| Offer | Buyer | Notes |
|---|---|---|
| Research subscription | CSOs, think tanks, academics | workspace seats, saved searches, bulk research export, API keys |
| Media licence | newsrooms | reports with editorial gate, embargo support (future) |
| Enterprise / institutional analytics | development partners, oversight bodies, large buyers | coverage dashboards, entity completeness reports |
| Supplier opportunity subscription | SMEs | alerts (needs email delivery), no bidding |
| Sponsored transparency research | donors | always labelled |
All paid tiers are **blocked** until PPRA confirms reuse in writing; `TL_COMMERCIAL_EXPORTS` stays off. No prices are set and no billing exists. Cost drivers (hosting, moderation, legal review, data refresh) have not been estimated; do that before pricing.

## 8. Impact metrics (to be measured; nothing measured yet)
Stories or reports citing TenderLens records (count, outlet); corrections accepted (a sign of data improvement) and median time to correct; entities whose published-field completeness rises over the pilot; procurement records reached per month; SMEs reporting a tender they found via Opportunities (self-reported); citizen observations approved and linked to a documented project. Every metric is reported with its coverage caveat.
