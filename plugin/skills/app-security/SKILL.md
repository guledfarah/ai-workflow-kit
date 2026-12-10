---
name: app-security
description: Security guidance for .NET Web APIs, Lambdas, Kafka services and Angular apps that handle personal data. Covers OIDC/JWT validation and policies, server-side authorization and ownership, overposting, input validation and output encoding, Angular XSS and sanitisation, CORS and security headers, rate limiting, parameterised SQL for DB2, Kafka and AWS IAM least privilege, secrets (never in code, tfvars, manifests, nuget.config or .npmrc), PII in logs, and OWASP ASVS L2. Use when touching authentication, authorization, input handling, uploads, headers, secrets, personal data, SQL, IAM or scripts, and in security reviews.
---
# Application security

Target: **OWASP ASVS 4.0 Level 2** (`references/asvs-l2-checklist.md`). Every security defect inherited from the legacy system (`SEC-##` in `docs/legacy/known-defects.md`) has a must-not-regress test.

## Authentication (API)
- JWT bearer from the organisation's OIDC provider: validate issuer, audience, lifetime and signing keys (metadata from the authority); no custom token parsing. Clock skew small.
- Service-to-service: client credentials or mTLS, as the platform provides; never a shared static key in code.
- The Angular app uses the OIDC library the team has standardised on (auth code + PKCE). Tokens are not stored in `localStorage` unless the team's ADR says so; prefer in-memory + refresh through the library or a BFF.

## Authorization
- Named policies (`[Authorize(Policy = …)]` / `RequireAuthorization`) on every endpoint, **and** resource checks in the handler (ownership, tenant, state). A fallback policy requires an authenticated user; anonymous endpoints are explicit.
- Ownership, status, IDs and timestamps come from the server. Commands and request DTOs carry only user-editable fields (overposting).
- Return 404 instead of 403 where existence would leak.
- Angular route guards are UX only; the API enforces.

## Input and output
- Validate at the API boundary (FluentValidation or DataAnnotations) with size limits on strings, collections and bodies; reject unknown enum values.
- **SQL:** parameters only (DB2 `@p`/`?` parameters through Dapper or the provider). No string-built SQL from input, no dynamic `ORDER BY` without an allow-list.
- Angular: interpolation and property binding are safe; `[innerHTML]` only with Angular's sanitiser; never `bypassSecurityTrust*` on user data; no `eval`, no dynamic `Function`.
- Redirects and URLs from users: allow-lists; `returnUrl` must be local.
- Uploads: size cap, content sniffing, no SVG/HTML, re-encode images, server-generated names, private storage, served with `nosniff`.
- Deserialisation: System.Text.Json with known types only; no polymorphic type names from input.

## Headers, CORS, transport
- HTTPS only (TLS at the OpenShift Route or ingress; HSTS on the app or edge).
- CORS: the exact Angular origins per environment from configuration; no `AllowAnyOrigin` with credentials.
- The Angular app's host sets CSP (`default-src 'self'`, `script-src 'self'`, `connect-src` = the API origins, `frame-ancestors 'none'`), `X-Content-Type-Options: nosniff`, `Referrer-Policy: strict-origin-when-cross-origin`.
- ProblemDetails errors never include stack traces or internal hostnames outside Development.

## Rate limiting and abuse
ASP.NET Core rate limiter per user or client on write endpoints and expensive queries; stricter limits on auth-adjacent endpoints. Paging is mandatory with a maximum page size. Kafka consumers bound retries and use a DLQ so poison messages can't loop.

## Cloud and platform
- AWS IAM least privilege per Lambda: specific actions on specific ARNs; no `*` on DynamoDB tables or Kafka (MSK) clusters.
- OpenShift: restricted SCC, non-root, read-only root filesystem where possible, no privileged pods, NetworkPolicies when the platform uses them.
- Secrets come from the platform (OpenShift Secrets via the external-secrets operator, AWS Secrets Manager or SSM, Azure DevOps secret variables or Key Vault). **Never** in code, `appsettings.*.json`, tfvars, manifests, `nuget.config` or `.npmrc`. Feeds authenticate through the credential provider or the pipeline's authenticate tasks.

## PII and logging
- PII inventory per spec (data section). Minimise what the API returns; Angular never receives fields it doesn't show.
- Structured logging (Serilog) with a destructuring or enrichment policy that masks emails, phones, tokens and anything named like a secret. Never log request bodies, query strings with personal data, or JWTs.
- The agent's shell never holds real secrets; hooks block reading `.env`, kubeconfigs and credential files and printing secret values.
