# ADR 0001: Testing strategy

- **Status:** Proposed
- **Date:** YYYY-MM-DD
- **Deciders:** <team>
- **Related:** ai-kit `testing` skill; ADR 0004

## Context
Agents write most of the code and the tests. Without a shared strategy they over-test trivia, under-test contracts and integration, and produce tests nobody can trace back to a requirement. DB2 can't be reached from tests (agents have no access and the schema belongs to the DBA), and the legacy C++ behaviour must be pinned before it is replaced.

## Decision
We will:
- **Trace every acceptance criterion to a test** tagged with its ID: `[Trait("AC","AC-030-04")]` or `[Trait("AC","AB1234-01")]` in .NET, `it('AB1234-01 …')` in Angular. `kit-check-slice` lists ACs without one. Security criteria (`-90..99`) get must-not-regress tests that stay forever.
- **Test at the cheapest level that proves the behaviour:**
  - domain and handlers: xUnit unit tests, no mocks of the domain;
  - API: `WebApplicationFactory` integration tests; Testcontainers for Kafka, DynamoDB Local or LocalStack;
  - DB2: repository tests against fakes or the team's existing DB2 test setup, mapped to the DDL in `docs/data/db2/`; never a real DB2 from an agent;
  - contracts: OpenAPI snapshot tests, Kafka schema compatibility tests, public API reports for packages;
  - Angular: component and store tests with the project's runner and `provideMockStore`; Playwright e2e for the main flows, with axe checks;
  - migration: golden-master tests in `tests/golden/<capability>/` built from legacy outputs (synthetic or masked data only).
- **Run tests through `kit-test`**, which reports failures and hangs quickly and keeps secrets out of the test environment.
- **Fix a bug test-first** (`/ai-kit:fix-bug`): the failing test lands with the fix.

## Consequences
- Positive: every requirement is visibly covered; reviewers can check coverage by ID; regressions of security fixes are caught.
- Negative / costs: tagging discipline; integration tests need Docker locally and in CI.
- Follow-ups: CI publishes test results and coverage (`azure-pipelines/templates/dotnet-build.yml`, `angular-build.yml`).

## Alternatives considered
| Option | Why not |
|---|---|
| Coverage percentage as the gate | Rewards trivial tests; says nothing about requirements |
| E2E-heavy testing | Slow and flaky; poor at locating faults |
| Agents testing against a shared DB2 test database | Agents have no DB2 access; shared state across teams |
