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

## Round 2

### Method
All checks are scripted and run in CI as tests: `tests/e2e/test_a11y_axe.py` (axe-core via the dev-only `axe-playwright-python`, every reachable screen for every role, 375px and 1280px, light and dark, 60 screen/role pairs x 4 = 240 page states), `tests/e2e/test_keyboard.py` (Tab/Shift+Tab/Enter/Space/Escape journeys), `tests/e2e/test_print_perf_layout.py` (print media, weight/requests/CLS, phone overflow, map bounds, phone menu), `tests/test_contrast.py` (token contrast, light and dark).

### Results
| Item | Before | After |
|---|---|---|
| axe serious/critical rule hits (page states) | 128 (124 `label-content-name-mismatch`: brand link on every page at desktop, county tiles on /analytics and /map; 4 `scrollable-region-focusable`: wide tables on /sources and /w/compare at 375px); 0 critical | 0 |
| axe moderate/minor (heading order, landmarks, empty table header) | present (also found by the sweep) | 0 |
| Token contrast (23 text pairs at 4.5:1, 4 UI pairs at 3:1, light and dark) | not measured by test | 56 checks pass; no token change was needed. Rendered text contrast is also covered by axe `color-contrast` in both themes |
| Page weight / requests / CLS, 375px (emulated, local) | not measured | /map 216 KB, 6 requests (Leaflet is 147 KB of that); /analytics 70 KB, 4; /tenders 48 KB, 4; /contracts/7 40 KB, 4. CLS 0.0000 on all |

### What was done
| Severity | Area | Problem | Fix |
|---|---|---|---|
| High | Phone navigation | Contracts, Suppliers, Entities, Indicators, Sources and About were unreachable on phones (top nav hidden, bottom bar has five links) | "Menu" button with all sections, 44px rows, Escape closes and returns focus; redundant Workspace/Create account buttons moved into it so the brand no longer truncates |
| High | Print | Printing in dark mode gave dark cards with black text; footer notices (not allegations, licence undeclared, synthetic data) were dropped | Print forces the light palette, adds `@page` margins and a print-only notice line carrying those honesty statements; report page checked too |
| High | Accessibility | Items above (name mismatches, scrollable regions) | Brand and county tiles named from visible text; wide tables get keyboard focus, region role and label when they scroll |
| Medium | Filter sheet (phone) | No focus move on open, no trap, no focus restore | Focus enters the sheet, Tab is contained, Escape restores focus to the Filters button; dialog semantics only while open |
| Medium | Errors | 500 showed a bare unstyled page; rate-limit 429 showed raw JSON to browsers | Both render the normal error page with plain advice (API paths still get JSON); no internals leaked (tested) |
| Medium | Headings | h3 results without an h2 | Visually hidden h2 on result lists |
| Low | Date picker | Native picker button had no focus style | Focus ring added |
| Feature | Saved searches | No rename; "new since saved" could not be reset | Rename and Mark as seen (owner-only, audited, tested) |
| Feature | Watchlist | None | Follow a tender or a procuring entity (buyer/agency); private list at /w/watchlist; owner-only, idempotent, audit entries `watchlist.add/remove`, migration 0002, authz-matrix and cross-user tests |
| Medium | Map | Leaflet map on phones | Measured: map box and all controls/markers stay inside the 375px viewport and the page has no horizontal overflow (test). The earlier "past viewport" report did not reproduce after the round 1 overflow fix |

Keyboard walkthroughs verify: skip link moves focus to main, visible focus indicator on every stop of 8 public pages, no trap through to the footer, search and open a result with the keyboard, filter sheet and Save-search dialog trap and restore focus, save, rename and follow by keyboard.

Risk-indicator public hiding was not touched.

Note on "org-scoped": TenderLens has no organisation or tenant model; every user-owned record (saved searches, collections, alerts, watchlist) is scoped to its owning user, and the tests assert that another user cannot see or remove it.

### Prototype sync
`design/prototype/` gained Rename, Mark as seen and a Watchlist page (simulated, still labelled "Simulated - design prototype", no network). It already had a mobile menu. Drift: the high-fidelity pages under `design/hifi/` and the print styles were not updated.

### Still open
- Real screen-reader testing (VoiceOver/NVDA), real low-end device and real throttled-network tests were not done. Performance numbers are local and emulated, uncompressed (the server does not gzip; HTML carries CSRF tokens so compression is left to a deployment decision).
- Swahili/other languages: the product has none.
- Watchlist sends no notifications (email is not configured in this build) and does not detect changes; it lists current state.
- Admin and moderator screens were swept with axe and spot-checked on a phone (Users and roles, Ingestion, Audit); no deeper usability study.
