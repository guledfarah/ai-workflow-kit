---
name: release
description: Cut a release of this repo. Picks the SemVer version, writes the CHANGELOG and release notes, checks readiness (green main, the test environment runs the commit, contract changes announced to consumers), has the user approve the production stage of the deploy pipeline and watches it, runs post-deploy checks (health endpoints, rollout status, error rates) and makes the rollback decision. For a package repo, the tag drives the publish pipeline. User-invoked only.
disable-model-invocation: true
argument-hint: "[major|minor|patch]"
---
# Release

Every step that changes something outside this repo needs the user's explicit go-ahead in this session. Use the **`release-manager`** agent for read-only checks; production changes run through the pipeline, never from the agent's shell.

## 1. Readiness (read-only)
- The main branch is green in CI; the test or staging environment runs the commit to release and its health checks pass.
- `CHANGELOG.md` Unreleased is complete; specs in it are `Done`; cards in it are closed or ready; no `Proposed` ADR blocks the release.
- **Contracts:** list API, Kafka event and shared-package changes since the last tag. A breaking change needs its consumers (`system-map.md`) ready or a compatibility window; say which.
- **Data:** DB2 changes are the DBA's and must already be in place in the target environment (ask the user to confirm). DynamoDB table or GSI changes are applied by Terraform before the app that needs them.
- Choose the version: breaking for consumers → major; features → minor; fixes → patch. Confirm with the user.

## 2. Prepare
- Move Unreleased to `## [X.Y.Z] - YYYY-MM-DD`; draft release notes in user language (card or spec IDs only).
- Commit `chore(release): vX.Y.Z` on a branch → PR → merge (as in `implement-feature`).

## 3. Deploy
- **App repos:** the deploy pipeline (`azure-pipelines/deploy.yml`) promotes the build through its environments. The user approves the production stage in Azure DevOps; the agent never approves a stage or runs `az pipelines run` without being asked (`guard-platform` asks). Watch with `az pipelines runs show --id <id>` or `gh run watch <id>`; on failure stop and report the failing step with a log excerpt.
- **Package repos:** the user (or the agent, with the user's go-ahead) pushes tag `vX.Y.Z`; the pipeline packs and publishes to the feed. The agent never runs `dotnet nuget push` or `npm publish`.
- **Lambda / infra:** the Terraform plan is reviewed in the PR; apply runs in the gated pipeline stage.

## 4. Post-deploy checks (read-only)
- `oc rollout status deploy/<name> -n <ns>` and `oc get pods -n <ns>`: all ready, no restarts climbing.
- Health endpoint returns healthy; key routes return 200; the Angular app loads and calls the API.
- Splunk for the last 15 minutes (`/ai-kit:splunk`): no new error templates for the new `version` in the structured logs, no crash loop in the raw index, and APM error rate, APM latency and RUM errors for the new version at baseline. Lambda: CloudWatch errors and throttles at baseline.
- Report the results in a table (`references/release-checklist.md`).

## 5. Rollback decision
- App bug, no contract or data change → redeploy the previous release through the pipeline (the user approves), or `oc rollout undo` **with the user's go-ahead**.
- A consumer broke on a contract change → roll back the producer, then fix forward with a compatible version.
- Data issue → stop. Restores are the DBA's (DB2) or the user's (DynamoDB point-in-time recovery). Give them the timestamps and runbook link.
- Record the outcome in the release notes; open a `fix-bug` follow-up for any incident.
