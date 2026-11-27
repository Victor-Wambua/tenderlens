# TenderLens — Accessibility (target WCAG 2.2 AA)

No conformance claim is made: an automated and scripted check was run on the prototype; manual screen-reader and user testing are still to do.

## Colour contrast (computed)
`contrast-results.md` lists every token pair in light and dark (text 4.5:1, graphics and input borders 3:1). Two real failures were found and fixed during design (input border, indicator border) before the final pass. A second check (`verification-results.md`) computes contrast from the rendered DOM for every text node on 12 screens in light and dark.

## Practices built in
- Semantic landmarks (header, nav with labels, main, footer), skip link as first Tab stop, one H1 per screen, focus moved to H1 on route change.
- Visible 3px focus ring in all themes; native controls; tab pattern with `role=tab`; native `<dialog>` for focus trap and Esc.
- Forms: persistent labels, hints via `aria-describedby`, `aria-invalid`, error summary with links, error text (not colour alone).
- Status by text + shape: chips carry words; low coverage is hatched; confidence meter has words; amendments are square markers.
- Charts: real text, “View as table” alternative, map has a list alternative; tile map tiles are focusable buttons with full aria-labels.
- Live regions: result counts, toasts, form errors (`role=alert`), loading skeleton `role=status`.
- Targets: 44px primary, ≥24px everywhere (checked on mobile tenders: no failures).
- `prefers-color-scheme`, `prefers-reduced-motion`; zoom/reflow to 320px without horizontal scroll (checked at 390px).
- Plain-language copy; no jargon without explanation (indicators explain rule and limits).

## Known gaps / to test
Screen-reader pass (VoiceOver, TalkBack), 200% zoom and text-spacing overrides, keyboard use of the schematic map pins beyond the tested Enter/Space, Swahili localisation, reading level check, and focus return after dialogs on every route.
