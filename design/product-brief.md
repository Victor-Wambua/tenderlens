# TenderLens — Product Brief and Research Confirmation

Status: Phase A (design). Research performed 27 Nov 2026. Everything below marked "opened" was fetched during this session; anything marked "search snippet" was seen only in a search result summary and is NOT verified. No data was scraped or bulk-downloaded in this phase, and no source terms were bypassed.

## 1. Product in one paragraph
TenderLens is an independent public-procurement intelligence platform: searchable tenders and awards, contract histories, supplier and entity profiles, transparent risk indicators (for further investigation, never allegations), a map of publicly documented projects, analytics that always disclose coverage, and a journalist/researcher workspace (saved searches, evidence collections, exports, source-linked reports). Kenya first; adapters designed so other OCDS-publishing countries can follow. TenderLens never submits bids or represents suppliers.

## 2. Verification of the spec's figures (MAPS report)
Page opened: https://ppra.go.ke/2024-maps-report/

| Spec claim | What the page states | Verdict |
|---|---|---|
| "34,000+ contracts worth KES 262.8bn in FY2023/24" | "over 34,000 contracts worth KES 262.8 billion were reported" (FY 2023/24) | Matches. Wording matters: the figure is contracts **reported**, not total awarded or total public procurement. TenderLens must say "reported", never "total spend". |
| "gaps in tender publication" | "Only about 73% of major procuring entities publish tender notices as required." No period or method stated | Matches in direction; the page gives no measurement method, so we quote it as the report's statement only. |
| "contract variations" | "Contract amendments and variations often go unreported." No figure | Matches; no number exists to cite. |
| "data accessibility" | Incomplete reporting hampers analysis; recommends e-GP data be "automatically captured, published, and accessible in machine-readable formats" | Matches. |
| "payment delays" | "many invoices paid beyond the 60-day legal limit"; no percentage | Matches; no percentage to quote. |

Mismatches / cautions: (a) the page does not publish a methodology or denominator for 34,000 / 262.8bn, so it is a headline from a third-party assessment, not a dataset we can reproduce; (b) the page is a summary — the full MAPS PDF was not opened here. The fetch tool summarises pages with a small model, so figures were cross-checked against the quoted strings it returned; a human should re-read the page before any public use.

## 3. Official Kenyan data sources — what is genuinely accessible

| Source | What I actually did / saw | Access reality for TenderLens |
|---|---|---|
| PPIP — https://tenders.go.ke (PPRA's Public Procurement Information Portal) | `curl` of https://tenders.go.ke/robots.txt returned HTTP 200 with `User-agent: *` / `Disallow:` (nothing disallowed). `/ocds` returns an HTML shell titled "PPIP" that renders client-side; the page text contains no description, licence or terms. | Public pages are reachable; robots permit crawling. **No terms-of-use or licence text was found**, and I did NOT probe for undocumented JSON endpoints. The data schema behind `/ocds` is therefore UNVERIFIED by me. Search results state an OCDS feed exists at tenders.go.ke/ocds (search snippet, unverified). |
| Open Contracting Data Registry entry for PPRA — https://data.open-contracting.org/en/publication/147 (opened) | Publisher PPRA via PPIP. **"The publisher has not declared a license."** Listed: tenders 262,961; awards 109,607; contracts 109,607; parties 818,997; suppliers 80,309. Coverage July 2018 – Oct 2026; updates daily at source; registry retrieves monthly (last: 3 Nov 2026). Downloads: gzipped JSON Lines per year/all-time, XLSX (row-limit truncation for some years), CSV tar.gz. | **Best candidate for the first authorised ingest**: documented OCDS bulk files, hosted by Open Contracting Partnership. Caveats the registry itself lists (last quality review Dec 2024): empty `awards`/`contracts` arrays in places; extreme outliers (top 1% of award/contract amounts dominate totals); invalid supplier org-identifier scheme; no buyer identifier scheme; some buyer/supplier names only in `buyer.name` / `awards.supplier.name`. **Licence is undeclared** → reuse permission is unclear; we must write to PPRA before any commercial/redistributed use, and show provenance + "reuse terms unconfirmed" in-product. |
| e-GP (National Treasury end-to-end system) | Search results (not opened in full): rollout directed Nov 2024, supplier webinars Apr–May 2025; built on OCDS; a Treasury notice says tender documents may be downloaded free from www.tenders.go.ke. OGP commitment KE0025: https://opengovpartnership.org/members/kenya/commitments/KE0025 (search result) says e-GP public portal data is downloadable as OCDS/CSV/PDF. | Claimed, not verified live. No go-live/compliance date confirmed. Treat as "to verify in Phase B". |
| ppra.go.ke (opened) | MAPS report page reachable. `/robots.txt` returned the standard WordPress rule (disallow /wp-admin/). Site sits behind Sucuri proxy. | Publications (reports, AGPO data) are fetchable as documents; no API. |
| Makueni County open-contracting portal — https://www.open-contracting.org/?p=11629 (opened) | Launched Dec 2019 at opencontracting.makueni.go.ke; built by Development Gateway; downloadable Excel and JSON/OCDS (per search snippet of Development Gateway's blog; the blog URL itself returned 404 when fetched). | Valid secondary adapter once licence/terms read; county-scale (133 contracts at launch, per OCP page). Not yet verified live. |
| OpenTender Kenya — https://ke.opentender.eu/download | HTTP **403** to automated fetch. | Could not open; do not rely on it. Search result claims OCDS JSON offered. |
| Office of the Auditor-General — https://www.oagkenya.go.ke | Not opened directly; search results show public PDF audit reports (national and county; e.g. 2024/25 summary), plus OGP/OCP commentary. The OCP article https://open-contracting.org/?p=4823 (opened, 21 May 2019) analyses OAG reports FY2013/14–2015/16: most violations post-award; ~1 in 4 statements unqualified. | PDFs are public documents; they are **unstructured** (tables in PDF). Phase B plan: manual/assisted extraction of cited findings into "documents" with page refs, never auto-linked to suppliers. |
| Controller of Budget / Treasury budget docs | Search only: budget implementation reviews appear as PDFs (some mirrored at libraryir.parliament.go.ke). | Unverified; PDF-only. Phase B. |
| Kenya open data portal (opendata.go.ke) | `curl` timed out after 20 s. | Not verified accessible. |

**Bottom line (honest):** The one *documented* bulk route is the PPRA/PPIP OCDS data as republished in the Open Contracting Data Registry, with **no declared licence**, known quality gaps, and awards/contracts that may be sparse. Everything else is either PDF-only, unverified, or blocked to automation. The MVP therefore ships (1) an OCDS JSONL importer + normaliser tested on a **labelled synthetic fixture**, (2) a configurable PPIP adapter that is OFF by default until licence and terms are confirmed with PPRA, (3) a manual "official document" importer for OAG/budget PDFs with citation metadata. No authentication is ever bypassed; request rate-limiting, a descriptive User-Agent and conditional GETs are mandatory.

## 4. Competitor / prior-art scan (only what I could open or see)
- **Open Contracting Partnership — Makueni risk dashboard and Data Registry** (opened, see above): the closest analogue; Makueni dashboard is for government users and county-scale. OCP Registry is a data host, not a citizen UI.
- **OpenTender (ke.opentender.eu)** — 403 to my fetch; existence per search result only.
- **PPIP itself** — official search UI; no cross-entity supplier profiles or indicators (not verified in depth; JS app).
- **Transparency International Kenya — Journalists Toolkit on Public Procurement** (search result, https://tikenya.org/wp-content/uploads/2024/04/Journalists-Toolkit-on-Public-Procurement.pdf): evidence that journalists want guidance, not a tool.
- International reference (not opened in this session): DIGIWHIST/Opentender (EU), Ukraine's Prozorro/DoZorro, Nigeria's BudgIT/Open Contracting tools. Treated as inspiration only; no claims made about them.

**Gap TenderLens targets:** cross-record supplier and entity profiles with explicit provenance, explainable indicators with documented methodology, coverage-aware analytics, and a research workspace — in one reproducible, source-linked product. This is a hypothesis; no user interviews were conducted.

## 5. Legal and ethical notes (not legal advice; counsel review required before launch)
1. **Defamation / false-light risk.** Indicators (e.g. "repeated awards") can be read as accusations. Mitigations: wording "indicator for further investigation, not an allegation" on every surface; mandatory methodology link, supporting records, confidence level and date; no ranking of "most corrupt"; no aggregate "risk score" on suppliers; right-of-reply and corrections workflow with visible "Correction under review" labels; an editorial/legal review gate on any published report; takedown/dispute SLA.
2. **Kenya Data Protection Act 2019.** Directors, owners or officials named in records are personal data (definition per ODPC guidance and the Act, https://www.odpc.go.ke/wp-content/uploads/2024/02/TheDataProtectionAct__No24of2019.pdf — surfaced by search, not read in full here). A journalism/public-interest exemption exists in s.52 but the sources I saw disagree on its scope and ODPC guidance for it is recent (ODPC journalism guidance note, Nov 2025, search result). Design response: store only what the official record publishes; minimise natural-person data; no profiling of individuals; documented lawful basis; a data-subject request path; need legal opinion on ODPC registration as data controller. **No compliance claim is made.**
3. **Source terms.** PPRA data: licence undeclared (registry). Need written confirmation of reuse rights; until then, show "reuse terms unconfirmed" and keep exports to non-commercial research. No terms text was found on tenders.go.ke.
4. **Citizen submissions.** Photos may include faces/number plates: upload re-encoding, EXIF stripping, face-blur guidance, moderation before publication; citizen observations never displayed as official findings.
5. **Accuracy of totals.** KES figures from partially reported data must always carry a coverage statement (see design system "Coverage Banner").

## 6. Personas (hypotheses to validate)
Journalist (Amina), Civil-society analyst (Brian), Supplier/SME owner (Wanjiru), Citizen (Otieno), Researcher (Dr. Njoroge), Platform admin/editor (Faith). See `user-journeys.md`.

## 7. Scope and non-goals
In scope (design): all MVP success items in the spec. Non-goals: bid submission, representing suppliers, scoring "corruption", real-time tender scraping of login-only areas, payments in the prototype.

## 8. Commercial model (design implications)
Free public discovery (search, profiles, map, methodology). Paid: research seats (workspace, saved searches/alerts, evidence collections, bulk export), media licence (reports with embargo/legal review), enterprise/institutional analytics, supplier opportunity alerts, sponsored transparency research (always labelled). Plans are shown as "Simulated" in the prototype.

## 9. Success metrics (design phase)
Task success on 6 core journeys in usability test (target ≥ 80%, to be measured later); every number on screen carries provenance link; every total carries coverage statement (checked by prototype script).
