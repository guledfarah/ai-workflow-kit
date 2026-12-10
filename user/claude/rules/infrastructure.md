---
paths:
  - "src/*.Infrastructure/**"
  - "src/*.Lambdas/**"
  - "src/*.Lambda.*/**"
  - "tests/*.IntegrationTests/**"
  - "tests/*.Integration.Tests/**"
---
# Infrastructure rules
- Adapters implement Application ports: DB2 (see the `db2` rule), DynamoDB, Kafka (see `messaging`), HTTP clients, AWS services.
- **DynamoDB:** design from the listed access patterns; no scans on request paths; conditional writes for invariants; a version attribute for optimistic concurrency; `LastEvaluatedKey` as an opaque cursor; no PII in keys.
- **HTTP clients:** typed `HttpClient` from `IHttpClientFactory` with resilience (timeouts, retry with jitter, circuit breaker); never log request or response bodies that contain PII or keys.
- **Lambda:** thin handlers that call Application handlers; DI built once per container; every handler idempotent; partial batch failures for SQS, streams and MSK; IAM per function.
- **Logging:** Serilog message templates with named properties, never string interpolation. Write to stdout only; apps never send to Splunk HEC directly. Every line carries `service`, `env`, `version`, `trace_id` and `span_id` (through the shared logging package). No PII, tokens or SQL parameter values in logs or span attributes (`/ai-kit:splunk`).
- Secrets come from options bound to Secrets Manager, SSM, OpenShift secrets or pipeline variables; never from files in the repo.
- Map provider errors (DB2 SQLCODE, DynamoDB `ConditionalCheckFailedException`, Kafka delivery errors) to `Result` failures by code, never by matching message text.
- Integration tests use Testcontainers or local emulators (Kafka, DynamoDB Local or LocalStack); never a shared or real environment, and never a real DB2.
