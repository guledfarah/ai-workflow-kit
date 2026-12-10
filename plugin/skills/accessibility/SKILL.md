---
name: accessibility
description: Make Angular apps accessible to WCAG 2.2 AA. Covers the checklist, WAI-ARIA Authoring Practices patterns (native HTML first, then Angular CDK a11y), focus management on route changes and dialogs, live announcements (LiveAnnouncer), accessible reactive forms and error summaries, the keyboard and screen-reader test protocol, axe tests with Playwright, angular-eslint template accessibility rules, and reduced motion. Use for any UI, component, page, design doc or test touching accessibility.
---
# Accessibility

The standard is WCAG 2.2 AA (the repo's `docs/design/accessibility-standard.md` if it has one). Patterns follow the WAI-ARIA APG; **native HTML first**, ARIA only when no native element fits.

## While building
- Structure: one `h1` per route, logical headings, landmarks (`header`, `nav`, `main`, `footer`), a skip link to `main`.
- **Route changes:** set the title (`TitleStrategy` or route `title`) and move focus to the `h1` (or `main`) after navigation; announce if the page loads data later.
- **Forms (reactive):** every control has a visible `<label for>`; help and error text linked with `aria-describedby`; `aria-invalid` on invalid touched controls; on a failed submit call `markAllAsTouched()`, render an **error summary** (role=alert or focused heading) with links to the fields, and move focus to it. Server errors (ProblemDetails `errors`) map to the same controls.
- **Async results:** `LiveAnnouncer` (CDK) or a `role="status"` region for success and counts, `role="alert"` for errors; don't move focus for toasts.
- **Dialogs:** native `<dialog>` or CDK Dialog / Material Dialog: focus trapped, returned to the trigger on close, Escape closes, labelled by its heading.
- Focus visible (≥ 3:1), logical order; no positive `tabindex`.
- Targets ≥ 24 px (44 px on touch). No information by colour alone. Reflow at 320 px and 400% zoom. `prefers-reduced-motion` respected (Angular animations off or reduced).
- Images: meaningful `alt`; decorative `alt=""`. Icon-only buttons have an accessible name that includes the object ("Delete address 2").
- Tables: `<th scope>`, captions; sortable headers are buttons with `aria-sort`.
- Lint: `@angular-eslint/template` accessibility rules on (`alt-text`, `label-has-associated-control`, `click-events-have-key-events`, `interactive-supports-focus`, `role-has-required-aria`, …).

## Tests (see `references/testing-a11y.md`)
1. Component tests: query by role and label; assert names, states and `aria-*`.
2. Playwright + `@axe-core/playwright`: every route (each theme, if the app has more than one); fail on `serious` / `critical`.
3. Playwright keyboard journeys for the critical flows (Tab, Shift+Tab, Enter, Space, Escape, arrow keys for composite widgets).
4. Manual per feature before Done: a screen reader smoke (NVDA + Chrome or VoiceOver + Safari) of the main journey; 200% and 400% zoom; forced colours / high contrast.

## Common fixes
| Smell | Fix |
|---|---|
| `div (click)` | `<button>` or `<a routerLink>` |
| Placeholder as label | Visible `<label>` + optional help text |
| `aria-label` duplicating visible text | Remove; use the visible text |
| Toast that steals focus | LiveAnnouncer / live region; no focus move |
| Submit disabled until valid | Enabled button + validate on submit + error summary |
| Dialog built from divs | Native `<dialog>` or CDK Dialog |
| Spinner with no text | `role="status"` with visually hidden "Loading orders" |
