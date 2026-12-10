# ASVS L2: project checklist (abridged)

| ASVS area | Control | Verified by |
|---|---|---|
| V1 Architecture | Layer rules; threat notes per spec (data section + authorization matrix) | spec review, architecture tests |
| V2 Authentication | OIDC provider; JWT validation (issuer, audience, lifetime, keys); PKCE in Angular | integration tests with test tokens |
| V3 Session | Short-lived access tokens; refresh through the OIDC library or BFF; sign-out revokes | e2e, integration tests |
| V4 Access control | Policies + handler resource checks; ownership from the server; 404 on hidden resources | AC tests, security must-not-regress tests |
| V5 Validation/encoding | Validators at the boundary; parameterised DB2 SQL; Angular sanitisation | unit tests, SQL review, lint rules |
| V7 Errors/logging | ProblemDetails; no stack traces outside Development; masked structured logs | integration tests, log review |
| V8 Data protection | PII minimised in responses; retention; encryption at rest (DynamoDB, S3) via Terraform | AC tests, platform review |
| V9 Communications | TLS at Route/ingress; HSTS; TLS to Kafka and DB2 | platform review |
| V10 Malicious code | Pinned dependencies; `npm audit` / `dotnet list package --vulnerable`; pipeline task versions pinned | `maintain`, CI |
| V12 Files | Upload pipeline: size, sniffing, re-encode, private storage | security tests |
| V13 API | Rate limits; CORS allow-list; OpenAPI as contract; max page size | integration tests |
| V14 Config | Secrets from the platform; `ValidateOnStart` options; security headers; restricted SCC | startup tests, header tests, platform review |
