---
paths:
  - "azure-pipelines/**"
  - "azure-pipelines.yml"
  - ".azuredevops/**"
  - ".github/workflows/**"
---
# Pipeline rules
- Layout: `azure-pipelines/ci.yml`, `deploy.yml` and `templates/*.yml`. GitHub-hosted repos build through an Azure Pipelines service connection, so there is one pipeline system.
- Pin task versions (`UseDotNet@2`, `NodeTool@0`) and tool versions; pin any third-party extension or GitHub action by version or SHA.
- CI: secret scan first (no secrets needed), then restore (`NuGetAuthenticate@1`, `npmAuthenticate@0`), build with warnings as errors, format and lint checks, tests with results and coverage published, `terraform fmt`/`validate`/`plan` on `infra/**`.
- Build once, promote the same artifact or image digest through environments. Production stages run behind an Environment with approvals and checks; branch policies make CI a required gate.
- Secrets only from secret variables, variable groups linked to a key vault, or service connections; never echoed or written to files that are published. Inputs reach scripts as `env:` values, never interpolated into script text.
- Packages are published only from `main` or a tag by the pipeline; agents never run `dotnet nuget push` or `npm publish`.
- No pipeline gives a PR from a fork access to secrets or service connections.
