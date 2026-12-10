---
name: maintain
description: Routine maintenance. Weekly, it checks outdated and vulnerable NuGet and npm packages (including the team's shared packages) and triages dependency PRs. Monthly, read-only, it checks runtime health (OpenShift pods, restarts, resource use, certificate expiry, Lambda errors and throttles, DynamoDB capacity and alarms), Terraform drift, base-image and runtime patch levels, and slow or skipped tests. Also runs upgrade playbooks (.NET LTS, Angular and NgRx majors, Terraform providers) and re-syncs MCP permission lists. User-invoked; can be scheduled.
disable-model-invocation: true
argument-hint: "[weekly|monthly|upgrade <target>|mcp-sync]"
---
# Maintain

Produce a report first; make changes only on a branch with the user's go-ahead.

## weekly
1. .NET: `dotnet list package --outdated --include-transitive` and `dotnet list package --vulnerable --include-transitive`.
2. Angular: `npm outdated` (or the pnpm/yarn equivalent) and `npm audit --omit=dev`.
3. Shared packages: newer versions of the team's NuGet and npm packages; read their CHANGELOGs; one package per PR (`shared-packages`).
4. Dependency PRs (Dependabot or Renovate): patch/minor with green CI → recommend merge; major → read release notes, plan a branch.
5. Pipeline tasks and container base images: newer pinned versions?
6. Report: package → current → latest → risk → action.

## monthly (read-only)
| Check | Command | Threshold |
|---|---|---|
| Pods | `oc get pods -n <ns>`, `oc adm top pods -n <ns>` | restarts climbing, memory > 80% of the limit → investigate |
| Certificates | `oc get route -n <ns> -o yaml` (TLS), the platform's cert tooling | expires < 30 days → act |
| Errors | logs summary for 30 days (`operations`) | new error types → `fix-bug` |
| Lambda | CloudWatch `Errors`, `Throttles`, `Duration` p95 | above the alarm baseline → investigate |
| DynamoDB | consumed vs provisioned capacity, throttled requests, PITR on | throttles > 0 → review the access pattern |
| Kafka | consumer lag per group (the team's tool), DLQ size | lag growing or DLQ > 0 → investigate |
| Drift | `terraform plan -detailed-exitcode` per environment (read-only) | exit 2 → report the drift; never apply |
| Runtime | base image and .NET patch in the Dockerfile vs latest | older than latest − 1 → plan |
| Tests | `kit-test all` summary; `grep -rnE "Skip *=\|Explicit *= *true\|\.skip\(\|xit\(\|fit\(" tests web` | a test > 10 s or a skip older than a month → fix or delete |

## upgrade <target>
See `references/playbooks.md`. Always: branch → upgrade → full tests + e2e → test environment soak → release.

## mcp-sync
For each MCP server in `.mcp.json` that is enabled: list its tools, diff against the allow/ask/deny lists in `.claude/settings.json`, propose updates (new mutating tools default to **ask**, irreversible ones to **deny**).
