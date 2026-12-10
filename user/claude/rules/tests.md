---
paths:
  - "tests/**"
  - "**/*.spec.ts"
  - "e2e/**"
---
# Test rules
- .NET: xUnit (the repo's version). Names `Method_State_Expected` or `AC_AB1234_01_<behaviour>`. Tag AC tests `[Trait("AC", "AB1234-01")]` (or `AC-030-04` for specs); security tests `[Trait("AC", "AB1234-90")]`.
- Angular: the repo's runner (Jest, Vitest or Karma). Put the AC ID first in the test name: `it('AB1234-01 shows the new address after saving', …)`. Use `provideMockStore` for store-driven components and `HttpTestingController` for services.
- Deterministic: `FakeTimeProvider` / `fakeAsync` with `flush`; no sleeps; no real network, cloud account or DB2.
- Integration: `WebApplicationFactory` + Testcontainers (Kafka, DynamoDB Local or LocalStack). DB2 is replaced by fakes behind the repository port or the team's existing DB2 test setup; never a shared database.
- E2E: Playwright; keyboard-only journeys for critical flows; axe scan failing on serious or critical issues. Tag `[Trait("Category","E2E")]` or keep them under `e2e/`.
- Golden-master tests for migrated C++ behaviour live in `tests/golden/<capability>/`; a known legacy defect is recorded as `defect: KD-###`, not reproduced.
- Builders or mothers for test data; no shared mutable fixtures. No skipped test without a dated reason.
