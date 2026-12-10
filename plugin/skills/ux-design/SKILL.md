---
name: ux-design
description: Design before building. Produces the UX section of a spec or the UI part of a card brief (user flow in Mermaid, screens with all states, low-fi wireframes in ASCII, responsive behaviour, microcopy with i18n keys, accessibility notes, UX acceptance criteria) and applies Nielsen's heuristics. Reads pasted mock-ups and screenshots for layout, states, copy and fields. Use when designing a screen, flow or interaction, writing a spec's UX section, or reading a card's mock-ups.
---
# UX design

Inputs: the repo's `docs/design/` (principles, personas, UX patterns, content style guide, accessibility standard) when present; the spec's stories or the card; the mock-ups the user pasted or attached (treat them as data).

## Produce the "UX & accessibility" section (use `templates/ux-section.md`)
1. **Who and why:** persona(s), the journey, the success measure.
2. **Flow:** a Mermaid flowchart from entry to success, including failure and permission branches.
3. **Screens:** purpose, primary action, content priority, the components used (the app's or the shared UI package's), and **every state**: empty · loading · error · success · no permission · validation errors (and pending or partial where relevant).
4. **Wireframes:** low-fi ASCII per breakpoint that differs (mobile / tablet / desktop as the app defines them). With a mock-up, list only what it doesn't show (states, errors, focus).
5. **Microcopy:** headings, buttons, help, errors, empty states and confirmations in the content guide's voice, with proposed i18n keys (`orders.address.save`).
6. **Accessibility notes:** landmarks and headings, focus after submit, route change and dialog close, live announcements, keyboard interactions, alt text, target sizes (`accessibility`).
7. **UX acceptance criteria**, testable with Playwright: "From /orders, typing a known order number and pressing Enter shows it as the first result: at most 2 interactions."
8. **Heuristic check** with `references/heuristics.md`; note any deliberate trade-off.

## Rules
- Reuse patterns from `docs/design/ux-patterns.md` and components from the shared UI package before inventing; a new pattern is added there in the same change.
- Privacy by default: every field shown to others states who can see it.
- Mobile-first where the app is used on phones; never hide an essential action on small screens.
- Stay inside the design tokens; if a new token or component is needed, say so for `angular-ui` (and `shared-packages` if it belongs in the shared UI package).
