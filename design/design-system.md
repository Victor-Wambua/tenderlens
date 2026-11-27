# TenderLens — Design System

Source of truth: `hifi/design-tokens.json` → generated `design-tokens.css` (by `tools/build-tokens.mjs`; prototype copy `prototype/tokens.css`). Contrast ratios: `contrast-results.md` (computed, all pairs pass).

## Identity
**Concept:** a *lens over a ledger*. The logo is a magnifier whose glass holds three ledger rules (`hifi/logo.svg`). The product feels like a well-kept public record: paper background, ruled lines, folio numbers, stamp-like chips, double-rule mastheads.
**Distinct from the other studio products** by: warm paper (not white/grey SaaS), serif headings, monospace folio/IDs and figures, ledger rules, document-style provenance footers, and a dedicated tile cartogram and amber “indicator” language.

## Colour (light / dark)
| Role | Light | Dark |
|---|---|---|
| paper (page) | #F6F3EA | #0E1715 |
| surface | #FFFFFF | #15211E |
| ink / muted | #17231F / #4A5752 | #E7EEE9 / #A5B3AD |
| primary (lens teal) | #0B5A52 | #62C7B7 |
| link | #1B4F8A | #8DB8F0 |
| indicator (amber) | #8A4B00 on #FBEFD9 | #F0B960 on #2E2312 |
| citizen (plum) | #5B3F8C on #EEE8F7 | #C3AEF0 on #2A2140 |
| synthetic label (slate blue) | #243A73 on #E4E9F5 | #A9BEF2 on #1B2540 |
| ok / danger | #1F6B3A / #A12B1F | #7CD39A / #FF9E92 |
Semantics are deliberate: **amber = indicator or coverage limit, never red** (red implies guilt; it is reserved for errors and urgent closing dates). **Plum = citizen observation. Teal = official record.**
Chart series c1–c6 (teal, ochre, blue, plum, slate, rust) and a five-step teal heat scale with per-step label colours.

## Typography
Headings: Iowan Old Style / Palatino / Georgia (system, no web fonts). Body: system sans. Figures, IDs, folio numbers: system monospace with tabular numerals. Scale: 12, 13, 15 (base), 17, 20, 26, 34 px. Line-height 1.55 body.

## Spacing, shape, elevation
4/8/12/16/24/32/48 px. Corners 3px (document-like) / 6px (large containers). Flat with hairline rules; shadow only for dialogs and the prototype panel. Min hit area 44px for primary controls, 36px for compact buttons (WCAG 2.2 AA minimum is 24px).

## Components
- **Masthead** with double rule, brand, top nav, tools. **Bottom nav** on phones (5 items, 58px).
- **Synthetic banner** (every screen): “Synthetic demonstration data … Simulated — design prototype.”
- **Coverage banner** (amber, left bar, bold “Coverage limitation”) wherever totals appear; always links to “How coverage is measured”.
- **Indicator card** (amber left border): name, “Indicator” chip, summary, confidence meter with text (Low/Medium/High), computed date, rule (“Why you see this”), limits, methodology and supporting-record links, and the dashed “Indicator for further investigation — not an allegation” label. Never a numeric score.
- **Chips**: official (teal), indicator (amber), citizen (plum), synthetic (slate), ok, bad, plain. Chips always carry text.
- **Record card / result item**, **key-value list**, **provenance footer** (dataset · ref · retrieved · class), **timeline** (circle = event, square = amendment, dashed = missing information).
- **Tables** (ruled, mono numerals) that turn into labelled cards below 700px.
- **Charts**: HTML bars and columns (real text at all widths), stacked method bar with legend, tile cartogram (47 counties; hatch = coverage < 60%; keyboard-focusable). Every chart has a “View as table” alternative and a source footnote. Colour is never the only encoding.
- **Forms**: label above, hint, inline error with text, error summary with jump links, `aria-invalid`, 3px error border.
- **Dialogs** (native `<dialog>`, focus trap, Esc), **toasts** (aria-live), **tabs** (ARIA tab pattern), **filter sheet** (bottom sheet on phones), **skeleton / empty / error** states.
- **Icons**: minimal stroke set (search, map, chart, bell, menu, home, folder) with text labels.

## Voice
“Recorded”, never “total”. “Not published”, never blank. “Indicator for further investigation — not an allegation”. “Citizen observation — not an official finding”. “Simulated — design prototype” for anything not real.

## Implementation notes
Plain CSS variables, no framework dependency; maps 1:1 to a Vue/React component library. Dark mode via `prefers-color-scheme` plus manual `data-theme`. Reduced-motion respected.
