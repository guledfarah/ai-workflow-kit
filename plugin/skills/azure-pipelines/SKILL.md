---
name: azure-pipelines
description: Write and review Azure DevOps YAML pipelines for .NET APIs, Angular apps, Lambdas, Terraform and shared NuGet/npm packages, for repos in Azure Repos or GitHub. Covers ci.yml and deploy.yml, templates, triggers and PR validation, caching, test and coverage publishing, environments with approvals and checks, service connections, feed authentication, package publishing, OpenShift and Terraform stages, and branch policies as merge gates. Use for anything under azure-pipelines/ or about CI/CD.
---
# Azure Pipelines

**Agents edit pipeline YAML and read runs (`az pipelines runs list|show`). Queuing a run (`az pipelines run`) asks the user (`guard-platform`).** Production stages are gated by environment approvals that only humans give.

## Layout
```
azure-pipelines/
  ci.yml                 PR validation + main builds
  deploy.yml             stages per environment (dev → test → prod) with environments and approvals
  templates/             dotnet-build.yml, angular-build.yml, terraform.yml, nuget-pack.yml, npm-pack.yml, oc-deploy.yml
```
The repo template ships starter files; adapt them, keep templates in a shared template repo if the team has one (`resources: repositories`).

## CI (`ci.yml`)
- Triggers: `pr` on main (Azure Repos uses a **build validation branch policy** instead of `pr:`), `trigger` on main with path filters.
- .NET: `UseDotNet@2` (version from `global.json`), restore with `NuGetAuthenticate@1` for the team's Azure Artifacts feed, `dotnet build -warnaserror`, `dotnet format --verify-no-changes`, `dotnet test` with TRX + coverage, `PublishTestResults@2`, `PublishCodeCoverageResults@2`.
- Angular: `NodeTool@0` (version from `.nvmrc`), `npmAuthenticate@0` for the feed `.npmrc`, `npm ci` with a `Cache@2` on the npm cache, `ng lint`, unit tests headless, `ng build --configuration production`; Playwright e2e on main or nightly.
- Terraform: `fmt -check`, `validate`, `tflint`, `checkov`, `plan` published as an artifact and summarised in the PR.
- Secret scan (gitleaks or the team's scanner) on new commits.
- Pin task major versions; pin container images by digest.

## Deploy (`deploy.yml`)
- Stages per environment using `deployment` jobs with `environment: <name>`; approvals and checks configured on the environment (prod: required approvers, business hours, branch control = main).
- Artifacts built once in CI and promoted; never rebuild per environment.
- OpenShift: `oc` via the team's service connection or a login task; `oc apply -k deploy/overlays/<env>` or `helm upgrade --install`; `oc rollout status` with a timeout; smoke test the health endpoint.
- Lambda/Terraform: `terraform apply` of the reviewed plan artifact in the gated stage only.
- Packages: pack on PR (validation), publish to the feed only from main or a tag (`shared-packages`); versions from tags or GitVersion.

## GitHub repos
Azure Pipelines builds GitHub repos through the GitHub service connection; checks report back to the PR, and branch protection requires them. No GitHub Actions duplicates.

## Secrets
Pipeline secret variables, variable groups linked to Key Vault, or AWS/OpenShift service connections. Never echo them; never write them to files in the workspace that get published as artifacts.
