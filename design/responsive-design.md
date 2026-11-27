# TenderLens — Responsive Design

Approach: **public side mobile-first** (citizens and businesses on phones); **analyst workspace desktop-first** with a purpose-built mobile layout, not a squeezed desktop.

## Breakpoints
- ≥ 1001px desktop: masthead nav, sticky filter panel beside results, two-column detail pages, workspace sidebar (240px).
- 701–1000px tablet: nav moves into a Menu dialog; filter panel becomes a bottom sheet; detail pages stack; sidebar hidden (Menu lists workspace pages).
- ≤ 700px phone: bottom tab bar; tables become labelled cards (`data-l` attributes); header shows only brand + one action; two-line coverage banner kept (never hidden); prototype control button lifts above the tab bar.

## Patterns
| Desktop | Phone |
|---|---|
| Filter sidebar | “Filters” button → bottom sheet (Done closes) |
| Result rows | Result cards (title first, facts wrapped) |
| Wide tables (users, runs, contracts) | One card per row with field labels |
| Map beside panel | Map, then panel, then list |
| Contract: facts + timeline left, indicators right | Facts, timeline, indicators in that order |
| Workspace sidebar | Bottom nav (Overview, Search, Evidence, Alerts, More) |
| Charts in 2-up grid | Single column; bar labels sit above bars |
| Tile map + detail side by side | Tile map then detail |

## Mobile specifics
44px minimum for primary controls and tab bar (58px); 24px minimum anywhere; 16px side gutters; native `<dialog>` as full-width sheets; numeric `inputmode`; no horizontal page scroll (verified at 390px on 33 screens); safe-area padding for the bottom bar.
Analyst on mobile: review corrections, moderate observations, approve reports and read alerts are all reachable and usable; bulk table work stays desktop-first.

## Evidence
Screenshots in `screenshots/` (`t-*-m.png`, `v-m-*.png`) and `hifi/img/*-mobile-*.png`.
