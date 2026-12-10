---
name: angular-ui
description: Build Angular 22 UI the team's way. Standalone components with signals for local state (signal, computed, input(), output(), model()), NgRx store for shared state (createFeature, selectors read with selectSignal, effects for side effects), RxJS for async (toSignal at the edges, takeUntilDestroyed, switchMap vs concatMap vs exhaustMap), typed Reactive Forms with server ProblemDetails mapped to controls, smart vs presentational components, OnPush, interceptors, guards, i18n, SCSS tokens, angular-eslint and tests. Use for any work under an Angular app or npm UI library.
---
# Angular UI

Follow the app's existing setup first (change detection, test runner, i18n library, UI kit); this skill is the default when the app has no precedent. Shared UI components come from the team's npm packages (`shared-packages`).

## Components
- Standalone, `ChangeDetectionStrategy.OnPush` (or zoneless, if the app is), `inject()` instead of constructor parameters.
- Signal APIs: `input()` / `input.required()`, `output()`, `model()` for two-way, `viewChild()`. Local UI state in `signal()`; derived values in `computed()`. `effect()` only to sync with non-Angular code (focus, storage, third-party widgets), never to set other signals.
- **Smart** components (route level) inject the store and dispatch; **presentational** components take inputs and emit outputs, with no store or HttpClient.
- Templates: built-in control flow (`@if`, `@for` with `track`, `@switch`, `@defer` for heavy below-the-fold parts). No method calls in templates other than signals.
- Every data view renders all states: loading, empty, error, success, no permission (`ux-design`).

## State: signals vs NgRx
| State | Where |
|---|---|
| Local to a component (open/closed, selected tab) | `signal` in the component |
| Form state | Reactive Forms |
| Shared across routes or components, server cache, entities | NgRx feature store |
| URL-driven (filters, page) | router params → store or `input()` with `withComponentInputBinding` |
Details, file layout and effect patterns: `references/ngrx-patterns.md`.

- Read store state as signals: `store.selectSignal(selectOrders)`. Selectors are memoised and composed with `createSelector`; components never compute from raw state.
- Actions via `createActionGroup` (`[Orders Page] Opened`, `[Orders API] Load Succeeded`): events, not commands.
- Side effects only in effects (or `@ngrx/signals` `rxMethod` if the app uses SignalStore for a feature). Reducers are pure.

## RxJS
- HTTP in services returning `Observable`; effects pick the flattening operator: **switchMap** for reads that a newer request supersedes (search, load), **concatMap** for writes that must keep order (save), **exhaustMap** to ignore repeats while busy (submit, login), **mergeMap** only for independent parallel work.
- No nested `subscribe`. Subscriptions in components use `toSignal(...)` or `takeUntilDestroyed()`.
- `catchError` inside the inner observable so the effect stream survives.

## Forms
- Typed Reactive Forms: `fb.nonNullable.group({...})` → `FormGroup<{…}>`; no `UntypedFormGroup`.
- Validators mirror the API's rules (length, required, pattern); the API stays the authority. Map ProblemDetails `errors` (`{ "Address.Postcode": ["…"] }`) to controls with `setErrors({ server: msg })`.
- Validate on submit with `markAllAsTouched()` and an error summary (`accessibility`); keep the submit button enabled.
- Use the `ControlValueAccessor` components from the shared UI package for custom inputs.

## HTTP, routing, auth
- `provideHttpClient(withInterceptors([...]))`: auth token (from the OIDC library), correlation ID header, error mapping (401 → sign-in, 403 → no-permission state, 5xx → error state with the `traceId`).
- API clients generated from the API's OpenAPI document (`dotnet-api`) or typed services; DTO types never hand-duplicated across apps (shared package if several apps need them).
- Guards (`CanActivateFn`) and resolvers are UX only; the API authorises.
- Monitoring: Splunk RUM is initialised in `main.ts` with a global `ErrorHandler` and attribute scrubbing (`/ai-kit:splunk`, `references/rum-angular.md`). The `fetch`/`xhr` instrumentation already records HTTP errors, so the error interceptor doesn't report them again.
- Lazy-load feature routes (`loadChildren` / `loadComponent`) and provide the feature store on the route (`provideState(ordersFeature)`).

## Styling and text
- SCSS with the design tokens (CSS custom properties) from the shared UI package; no raw hex colours or hard-coded spacing in component styles (`style-lint` warns). Logical properties (`margin-inline-start`).
- User-visible text through the app's i18n (`$localize`/`i18n` attributes or the app's translation library); no hard-coded strings in templates.

## Quality and tests
- `@angular-eslint` (including template accessibility rules), `@ngrx/eslint-plugin`, Prettier. Run them through `ng lint`.
- Unit tests with the app's runner (`kit-test web <App>`): presentational components with inputs; smart components with `provideMockStore` and selector overrides; reducers and selectors as pure functions; effects with `provideMockActions` and a stubbed service; services with `HttpTestingController`. Name tests with the AC ID: `it('AC-040-03 shows the new address after saving', …)`.
- E2E with Playwright + axe for the critical journeys (`accessibility`).
