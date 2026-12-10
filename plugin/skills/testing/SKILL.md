---
name: testing
description: Write and run tests for .NET Web APIs, Lambdas, shared packages and Angular apps. Covers the test pyramid and project map, naming, builders, integration tests with WebApplicationFactory and Testcontainers (Kafka, DynamoDB Local or LocalStack), DB2 code tested without a real DB2, contract tests, Angular unit tests with NgRx mock store, Playwright e2e, AC traceability with [Trait("AC",…)] and it('<AC> …'), security must-not-regress tests, and running everything through kit-test. Use when adding or fixing tests, or checking AC coverage.
---
# Testing

Project map: `references/test-projects.md`. The repo's testing ADR (if any) wins over this skill.

## Pyramid
Unit (domain, application, NgRx reducers and selectors, pure functions) ≫ integration (API endpoints, repositories, consumers, on real containers) > component (Angular TestBed) > e2e (Playwright, critical journeys). Push tests as low as they can still prove the AC.

## .NET conventions
- xUnit (v3 where the repo has it); `sealed` test classes; `Method_State_Expected` or `AC_040_03_Description`.
- `[Trait("AC", "AC-040-03")]` on every acceptance test (card ACs: `[Trait("AC", "AB1234-01")]`); `[Trait("Category", "E2E")]` for e2e.
- Builders per aggregate (`new OrderBuilder().Open().ForCustomer(id).Build()`). Time: `FakeTimeProvider`. HTTP: fakes or WireMock.Net. Never sleep; await a condition.
- **Integration:** `WebApplicationFactory<Program>` + Testcontainers. Kafka: `Testcontainers.Kafka`. DynamoDB: DynamoDB Local or LocalStack container. Auth: a test authentication handler that issues the roles in the authorization matrix.
- **DB2:** agents never connect to a real DB2. Test the query code with the repo's existing approach (a DB2 container if the team already has a licensed image and fixture, otherwise repository fakes + SQL text assertions on parameterisation). Never invent test data that implies schema you don't have.
- **Contracts:** snapshot the OpenAPI document and the event schemas; a breaking diff fails the test.

## Angular conventions
- The app's runner (Jest, Karma/Jasmine or Vitest) as configured; don't switch runners in a feature PR.
- Test names start with the AC: `it('AC-040-03 shows the new address', …)`.
- Components: TestBed with `provideMockStore({ initialState })`, `overrideSelector`; query by role and label (Testing Library if the app has it). Reducers and selectors: plain unit tests. Effects: `provideMockActions` + marbles or `firstValueFrom`.
- HTTP: `provideHttpClientTesting()` + `HttpTestingController`; verify no outstanding requests.
- E2E: Playwright against a running app with the API mocked (`page.route`) or a test environment; `@axe-core/playwright` on every route.

## Running
**Agents run tests only through `kit-test`** (`guard-tests` refuses `dotnet test`, `ng test`, `npm test` and friends). Run it in the background and watch for its end-state lines (`^(BUILD FAILED|FAIL|HANG|DONE|SUMMARY|BUSY)`):
- `kit-test` runs every .NET and web suite; `kit-test dotnet Orders` one .NET project (unique partial name); `kit-test web shop-app` one app; options after `--` go to the runner; `--no-build` skips the build.
- One run per machine: a second exits 75 (`BUSY`). A suite with no output for the hang timeout prints `HANG` with its last lines and is stopped (exit 7). Logs are under `.cache/ai-kit/test-runs/<UTC>/`.
- Skipping a test (`Skip =`, `Explicit`, `xit`, `.skip`) asks the user; a quarantine needs a reason, a date and the command that runs it.

## AC coverage
`kit-check-slice <spec-or-card> <AC>…` lists ACs without a tagged test and the docs that didn't change. Every AC in scope must have a test before the spec or card is Done.

## Coverage
Use the repo's gate if it has one. Test behaviour, never write tests just for the number.
