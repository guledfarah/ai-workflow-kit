# Slice checklist

| Step | Done when |
|---|---|
| Gate | Spec Approved / In progress, or brief agreed (M) / tier S; branch created from an up-to-date main |
| Plan | Every AC in the slice maps to a layer and a test; matching skills and rules read from `stack-map.md` |
| Domain | Invariants in the model, not in handlers or components; unit tests |
| Application | Commands carry only user-editable fields; handler returns `Result<T>`; validator; authorization checked in the handler |
| Infrastructure | DB2: parameterised SQL against the saved DDL, no DDL, short transactions. DynamoDB: access pattern documented, conditional writes. Kafka: versioned contract, idempotent consumer, outbox when the write and the publish must agree |
| API / Lambda | ProblemDetails errors; policy on every endpoint; OpenAPI updated; Lambda handler idempotent |
| Angular | Typed forms; NgRx for shared state, signals for local; no subscribe without teardown; every state rendered; strings through i18n |
| Packages | Public API change tracked; SemVer bump; CHANGELOG; no local fork of a shared package |
| Infra | `terraform fmt`/`validate` clean, plan attached; manifests have probes, resources and no inline secrets |
| Tests | Every AC has a tagged test; security must-not-regress tests; touched suites green through `kit-test` |
| Quality | Build with warnings as errors; `dotnet format --verify-no-changes`; `ng lint`; Prettier |
| Run | App or function run locally and the change exercised (or the reason it wasn't) |
| Trace | `kit-check-slice` prints `OK nothing missing` |
| Review | Triggered reviewers ran once; high and medium findings fixed |
| Docs | Spec status or brief record, CHANGELOG, roadmap line; ADR if a decision was made; `system-map.md` if a contract changed |
| PR | Template filled; card linked; `## Reviews (<sha>)`; publish commands run on their own |
