---
name: dotnet-api
description: Build .NET 10 ASP.NET Core Web APIs. Covers Program.cs composition, controllers or minimal APIs (match the repo), Result to HTTP mapping, ProblemDetails with IExceptionHandler, validation errors shaped for Angular forms, JWT/OIDC authentication with policies, built-in OpenAPI as the contract consumed by Angular client generation, API versioning and backward compatibility, CORS for the Angular origins, rate limiting, health checks for OpenShift probes, options validation, and WebApplicationFactory integration tests. Use when adding or changing endpoints, middleware, API configuration or API tests.
---
# .NET Web API

## Composition (`Program.cs`)
Order: configuration and options (`ValidateDataAnnotations().ValidateOnStart()`) → logging (Serilog compact JSON to stdout, with the trace enricher) and tracing (Splunk APM via OpenTelemetry; `/ai-kit:splunk`) → `AddApplication()` / `AddInfrastructure(config)` → authentication and authorization → ProblemDetails + exception handler → rate limiter → CORS → OpenAPI → health checks. Pipeline: exception handler → HSTS (if TLS terminates here) → CORS → authentication → authorization → rate limiter → endpoints. Keep `Program.cs` short; group registrations in extension methods per layer.

## Endpoints
- Use the repo's style: controllers (`[ApiController]`) or minimal APIs with `MapGroup("/orders").RequireAuthorization(Policies.Customer)`. Don't mix styles in one service.
- Endpoints are thin: bind → `sender.Send(command, ct)` → `result.ToHttpResult()`. No data access or business rules in endpoints.
- `Result` mapping: Success → 200/201/204; Validation → 400 `ValidationProblem` (field errors keyed by property path); NotFound → 404; Forbidden → 403 (or 404 where existence must not leak); Conflict → 409; Unexpected → 500 ProblemDetails with `traceId` only.
- Accept and return DTOs (records). Never bind entities. Request DTOs carry only editable fields (`app-security`).
- `CancellationToken` flows through every async call.

## Contract: OpenAPI and compatibility
- Built-in OpenAPI (`AddOpenApi()` / `MapOpenApi()`); the document is the contract for the Angular apps and other consumers (`system-map.md` lists them). Commit a snapshot (`docs/contracts/openapi.json` or a contract test) so a diff shows breaking changes.
- **Additive changes only** within a version: new optional fields, new endpoints. Renames, removals, type changes and new required fields are breaking: add a version (`/v2` or `Asp.Versioning`), keep the old one until consumers move, and list the consumers in the spec.
- The Angular client is generated from the document (the team's generator) or hand-typed in a shared npm package; either way regenerate in the consumer repos as per-repo tasks.

## Security
- `AddAuthentication().AddJwtBearer(...)` with authority and audience from configuration; policies in one `Policies` class; a fallback policy requiring an authenticated user.
- CORS: exact Angular origins per environment from configuration, and `WithExposedHeaders("Server-Timing")` so that Splunk RUM can link browser requests to APM traces.
- Rate limiting: per-user partitions on writes and expensive queries.
- Details: `app-security`.

## Health and hosting
- `/health/live` (no dependency checks) and `/health/ready` (DB2, Kafka, DynamoDB as used) for the OpenShift liveness and readiness probes (`openshift-hosting`).
- Listen on the port OpenShift expects (`ASPNETCORE_HTTP_PORTS=8080`), behind the Route's TLS; `ForwardedHeaders` configured for the router.
- Graceful shutdown: honour `SIGTERM`; set `HostOptions.ShutdownTimeout` below the pod's termination grace period.

## Tests
- `WebApplicationFactory<Program>` integration tests with a test authentication handler issuing claims per role; Testcontainers for Kafka and DynamoDB Local/LocalStack; DB2 replaced by the team's fake or test fixture (`db2-data-access`).
- Every endpoint: happy path, validation error shape, unauthenticated (401), wrong user (404/403), and the AC traits.
- A contract test that fails when the OpenAPI document changes in a breaking way.
