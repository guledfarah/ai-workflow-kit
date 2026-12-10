# Stack map

How agents find the right guidance. `architect`, `code-reviewer` and `implement-feature` read this table first, then open only the skills (`/ai-kit:<skill>`) and rules that match the files in the plan or diff. Reviewers check against the **rules**; skills hold the how-to.

Rules live in `~/.claude/rules/ai-kit/` (or the repo's `.claude/rules/` if `init-repo` copied them). Skills come from the ai-kit plugin. Adjust the paths to this repo's layout; keep the skill and rule names as they are.

| Path or concern | Skill | Rule |
|---|---|---|
| `src/**/Domain/**` | `domain-modeling` | `domain` |
| `src/**/Application/**` | `application-layer` | `application` |
| `src/**/Api/**`, `Program.cs` | `dotnet-api` | `application` |
| `src/**/Infrastructure/**` | — | `infrastructure` |
| `*Db2*`, `docs/data/db2/**` | `db2-data-access` | `db2` |
| `*Dynamo*` | `dynamodb` | `infrastructure` |
| `*Kafka*`, `contracts/events/**`, `docs/architecture/event-catalog.md` | `kafka-messaging` | `messaging` |
| `src/**/Lambdas/**`, `*Function.cs` | `aws-lambda` | `infrastructure` |
| `web/**`, `projects/**` (Angular) | `angular-ui` | `angular` |
| `*.csproj` / `package.json` using shared packages; package repos | `shared-packages` | `shared-packages` |
| `infra/**/*.tf` | `terraform` | `terraform` |
| `deploy/**` | `openshift-hosting` | — |
| `azure-pipelines/**` | `azure-pipelines` | `pipelines` |
| `legacy/**`, C++ sources | `cpp-migration`, `legacy-analysis` | — |
| `tests/**`, `*.spec.ts` | `testing` | `tests` |
| `docs/**` | — | `docs` |
| Auth, input handling, PII, secrets, headers | `app-security` | — |
| Logging, tracing, RUM setup (`Program.cs` logging, `main.ts`, `ErrorHandler`); Splunk searches and incidents | `splunk` | — |
| UI states, forms, keyboard, contrast | `accessibility`, `ux-design` | `angular` |
