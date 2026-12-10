# Test projects (typical layout; adjust to the repo)

| Project / folder | Covers |
|---|---|
| `tests/MyApp.UnitTests` | domain aggregates and value objects, handlers, validators, authorization decisions |
| `tests/MyApp.IntegrationTests` | API endpoints and policies (WebApplicationFactory), DynamoDB repositories, Kafka producers/consumers (Testcontainers), DB2 query code with the team's fixture or fakes |
| `tests/MyApp.ContractTests` | OpenAPI snapshot, event schema compatibility, consumer-driven contracts if used |
| `tests/MyApp.ArchitectureTests` | layer rules (NetArchTest or ArchUnitNET), banned APIs (`DateTime.Now`), no DDL strings |
| `tests/MyApp.Lambda.Tests` | Lambda handlers with test events; idempotency |
| `tests/Shared` | builders, fakes (`FakeCurrentUser`, `FakeClock`), fixtures |
| `web/src/**/*.spec.ts` | Angular components, reducers, selectors, effects, services |
| `web/e2e/**` | Playwright journeys + axe |
