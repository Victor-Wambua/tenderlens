# TenderLens — Information Architecture

Diagram: `ia-sitemap.svg` (also below as text).

## Sitemap
```
Public
  Home  -> search
  Tenders (search + filters) -> Tender detail
  Contracts -> Contract detail (history, indicators)
  Suppliers -> Supplier profile (Overview | Contracts | Entities | Indicators | Sources)
  Entities  -> Entity profile (publication completeness, awards by supplier, indicators, tenders)
  Analytics (coverage banner, charts, county tile map)
  Project map -> project panel (official | inspection | citizen observation)
  Indicators -> Indicator methodology
  Opportunities (supplier matching + alert)
  Sources and coverage | Disclaimer | Report an error | Plans
  Auth: Sign in -> Two-step | Sign up
Workspace (/w, signed in)
  Overview | Advanced search | Compare | Saved searches | Collections -> Collection
  Reports | Exports | Alerts
  Data: Ingestion | Corrections | Field submissions
  Admin: Users and roles | Audit log
  Account: Profile and security
```

## Navigation per role
| Role | Primary nav |
|---|---|
| Visitor / citizen | Tenders, Contracts, Suppliers, Entities, Analytics, Map, Indicators, Opportunities; Sign in |
| Supplier | Same + Opportunities highlighted; alerts, tracked tenders |
| Journalist / researcher / analyst | Public nav + Workspace (search, compare, saved, collections, reports, exports, alerts) |
| Editor | Analyst + report approval, corrections, moderation |
| Admin | Editor + ingestion, users and roles, audit log |
| Field contributor | Map + contribute; own submissions |

Mobile: bottom tabs (Tenders, Map, Analytics, Alerts, More) public; (Overview, Search, Evidence, Alerts, More) workspace. More opens a modal list.

## Content model (objects and links)
Entity 1–n Tender 0–1 Contract(Award) n–1 Supplier. Contract 0–n Variation, 0–n Extension, 0–1 Completion. Project 0–1 Contract, 0–n Inspection (official), 0–n Observation (citizen). Indicator = computed from records; stores rule id, confidence, supporting record ids, computed date. Every record: source dataset, source ref, retrieved date, data class.

## Labelling rules
Data class chip on records; “Not published” instead of blanks; “recorded” never “total”; “Indicator” never “red flag” as a score.
