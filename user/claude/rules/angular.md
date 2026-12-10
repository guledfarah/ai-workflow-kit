---
paths:
  - "web/**"
  - "projects/**"
  - "src/app/**"
  - "**/*.component.ts"
  - "**/*.component.html"
  - "**/*.scss"
---
# Angular rules
- Standalone components with `ChangeDetectionStrategy.OnPush` (or the repo's zoneless setup); `input()`, `output()`, `model()`; the built-in control flow (`@if`, `@for` with `track`).
- **State:** signals (`signal`, `computed`) for local state; NgRx for shared and app state (`createFeature`, memoised selectors read with `store.selectSignal`, effects for side effects); the URL for shareable state. `effect()` only for syncing with the outside world.
- **RxJS:** `toSignal`/`toObservable` at the edges; `takeUntilDestroyed`; no nested subscribes; `switchMap` for searches, `concatMap` for ordered writes, `exhaustMap` for submits.
- **Forms:** typed Reactive Forms (`FormGroup<…>`, `nonNullable`); validators mirror the API's rules; server ProblemDetails field errors map onto the controls.
- Smart (routed, store-aware) vs presentational (inputs and outputs only) components. Shared UI comes from the team's npm UI package; don't copy its components.
- Guards and resolvers are conveniences; the API enforces. No `innerHTML` from untrusted data, no `bypassSecurityTrust*`, no tokens in local storage unless an ADR says so.
- Every user-facing string goes through i18n; dates and numbers are locale-aware. SCSS uses design tokens (CSS custom properties) and logical properties, never raw colours or px for spacing.
- **Splunk RUM** is set up once: `SplunkRum.init` in `main.ts` before bootstrap, through the shared RUM package if there is one, plus a global `ErrorHandler`. No personal data in URLs, route names, global attributes or custom span attributes: IDs go in path segments that the exporter scrubs, search terms in state or a POST body. Text is masked by default. The RUM token may be in an environment file; the org access token never is (`/ai-kit:splunk`).
- Every screen handles empty, loading, error, success and no-permission states, plus pending on submit. WCAG 2.2 AA: labels, focus management after navigation and dialogs, error summary, `aria-describedby`/`aria-invalid`.
