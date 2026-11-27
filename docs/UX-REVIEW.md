# UX review

## Method
Ran the app on synthetic demo data (port 4320 range) and captured screenshots with the repo's Playwright/Chromium at 1280x800 and 375x812, light and dark, for public pages (tenders, contracts, suppliers, tender, analytics, map) and signed-in analyst workspace pages (advanced search, saved searches, alerts, overview, collections). Mobile horizontal overflow was measured with a DOM script. Reviewed against the design system and WCAG 2.2 AA heuristics. Focus: search/filter density, chart and map accessibility, workspace flows, mobile tables.

## Findings
| Sev | Screen | Problem | Fix | Status |
|---|---|---|---|---|
| High | All pages, phone | Masthead overflowed by 5px at 375px (signed out), causing horizontal page scroll | Tighter masthead spacing and brand size on phones | Fixed |
| High | Workspace pages | Content column shrank to its content and centred in the main area instead of using the available width | `.ws-main` no longer inherits centred max-width | Fixed |
| High | Alerts | Alerts could be created but never removed; empty state missing | Owner-only delete with confirmation, empty state, test added | Fixed |
| Medium | Tender search, tablet/phone | Closed filter sheet stayed in the tab order and accessibility tree | Hidden with `visibility` when closed | Fixed |
| Medium | Tender search | 12 stacked filter fields, long column | Date range and estimate range shown as side-by-side pairs; tighter spacing | Fixed |
| Medium | Map | Map used `role="application"` (traps screen-reader keys); no way to bypass it | `role="group"`, skip link to the project list | Fixed |
| Medium | Alerts | Copy said matches are listed "on this page"; they are on Opportunities | Copy corrected | Fixed |
| Medium | Mobile | Small buttons below 44px (`btn sm`) | 44px on phones | Fixed |
| Low | Charts | Bars/cartogram already have titles, aria-labels and "View as table" | None needed | OK |
| Low | Saved searches | No rename/edit; no mark-as-seen for "new since saved" | Needs new behaviour | Not fixed |
| Low | Watchlists | No watchlist feature exists in the product | Out of scope for a UX pass | Not fixed |

The risk-indicator public-hiding behaviour was not touched.

## Not reviewed / not done
Print styles, loading/error states beyond the pages above, screen-reader testing with real assistive tech, contrast re-measurement (existing `design/contrast-results.md` relied on). The design prototype under `design/` was not changed (these are server-app fixes); minor drift on the filter pair layout and masthead.

Screenshots: `docs/screenshots/ux-review/` (before-/after-).
