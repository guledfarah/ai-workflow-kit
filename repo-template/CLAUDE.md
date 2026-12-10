Repo kind: api <!-- api | angular-app | nuget-lib | npm-lib | lambda | infra -->

# MyApp — repo instructions

The workflow (golden rules, lifecycle, Definition of Done, behavioural guidelines) comes from the **ai-kit** user-level install: `~/.claude/CLAUDE.md` imports the kit's `core.md`, and the `ai-kit` plugin supplies the skills (`/ai-kit:<skill>`), agents and hooks. This file holds only what is specific to this repo, and wins where the two differ.

## 1. Mission and sensitivity
<!-- One or two sentences: what this repo does, for whom, and what data it holds. -->
MyApp <does what> for <whom>. It handles <personal / financial / none> data. **Privacy is the default**: show the minimum, enforce authorisation on the server, never log or echo PII or secrets.

## 2. Repo map
```
CLAUDE.md  AGENTS.md  CHANGELOG.md  .mcp.json        this file · shared entry for Copilot and people · changes · MCP servers (off)
.claude/   settings.json (permissions, plugin on) · ai-kit.json (guard settings)
docs/      README.md (map) · roadmap.md · specs/ · adr/ · architecture/ · data/db2/ · contracts/ · legacy/ · design/ · ops/ · runbooks/ · work/
azure-pipelines/   ci.yml · deploy.yml · templates/
src/       <MyApp.Domain · MyApp.Application · MyApp.Infrastructure · MyApp.Api>   (api, lambda)
web/       <Angular workspace>                                                       (angular-app, npm-lib)
infra/     <Terraform: modules/, envs/>                                              (infra, lambda)
deploy/    <OpenShift manifests, Helm or Kustomize>                                  (api, angular-app)
tests/     <unit, integration, golden/>
legacy/    <read-only legacy sources, if vendored>                                   (read_only in ai-kit.json)
```
Delete the lines that don't apply to this repo kind.

## 3. Stack and versions
- .NET **10 LTS** Web API (`net10.0`); ASP.NET Core, built-in OpenAPI; xUnit; Testcontainers.
- Angular **22**: standalone components, signals, NgRx store + effects, RxJS, typed Reactive Forms; ESLint + Prettier; Playwright e2e.
- Data: DB2 (shared with the legacy apps, owned by the DBA, read through `Net.IBM.Data.Db2`), DynamoDB.
- Messaging: Kafka (Confluent.Kafka, Schema Registry).
- Platform: OpenShift, AWS Lambda (.NET), Terraform, Azure DevOps Pipelines and Boards; repos on Azure Repos or GitHub.
- Shared packages: NuGet and npm from the team feed `<feed-name>`.

Version policy: .NET LTS only; Angular majors one at a time with `ng update` (and the matching `@ngrx/*` update).

## 4. Repo-specific rules
<!-- Only what this repo adds to the kit's golden rules. Examples: -->
- <This API owns topic `orders.order-events.v1`; every change follows `docs/architecture/event-catalog.md`.>
- <DB2 tables read: `ORD.ORDERS`, `ORD.ORDER_LINES` (DDL in `docs/data/db2/`). Writes only to `ORD.ORDER_NOTES`.>
- <The legacy C++ sources for this area live in `LegacyApp` (sibling repo `legacy-orders`).>

## 5. Definition of Done additions
<!-- Items on top of the kit's DoD for this repo kind, e.g. -->
- <OpenAPI document regenerated and the Angular client rebuilt.>
- <Package repos: public API report updated; CHANGELOG entry under the next version.>

## 6. Commands
```bash
dotnet build MyApp.slnx -warnaserror
dotnet test MyApp.slnx
dotnet format MyApp.slnx --verify-no-changes
dotnet run --project src/MyApp.Api
# Angular (web/)
npm ci --prefix web
npm run lint --prefix web
npm test --prefix web -- --watch=false
npm run e2e --prefix web
# Terraform (infra/) — agents run only these
terraform -chdir=infra/envs/dev fmt -check
terraform -chdir=infra/envs/dev validate
terraform -chdir=infra/envs/dev plan
kit-test [all|<project>…]          # how agents run tests (guard-tests)
kit-check-slice <spec|card> <AC>…  # ACs without a tagged test; missing CHANGELOG or spec change
```

## 7. Workflow settings
- **Default branch:** `main`
- **Git host:** azdo <!-- azdo | github -->
- **Work items:** Azure Boards, project `<project>` <!-- or GitHub Issues -->
- **Brief record:** commit <!-- commit | pr | file | work-item: where an agreed card brief is kept (see /ai-kit:implement-card) -->
