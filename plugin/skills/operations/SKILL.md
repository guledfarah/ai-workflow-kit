---
name: operations
description: Run .NET APIs on OpenShift and .NET Lambdas on AWS in production. Covers structured logging with Serilog and trace IDs (searched in Splunk), health checks for OpenShift probes, ProblemDetails, metrics and alerts, CloudWatch for Lambda, Kafka consumer lag and DLQs, read-only diagnostics with oc and aws, the incident runbook, backups and restores (DynamoDB PITR; DB2 belongs to the DBA), and runbook templates. Use for production issues, monitoring, logging, health checks, incidents, backups or runbooks.
---
# Operations

All diagnostics here are **read-only**. Changes (`oc rollout restart`, scaling, `aws … update-*`) go through `guard-platform`, which asks the user, and are journalled in `docs/ops/journal.md`. Use the `platform-operator` agent for multi-step diagnostics.

## Built into every service
- **Logging:** Serilog writes compact JSON to stdout, and the OpenShift collector forwards it to Splunk as structured events. Each request gets one line with the method, the route template (no query string), status, elapsed time and user ID. Every line carries `service`, `env`, `version`, `trace_id` and `span_id`, and ProblemDetails carries `traceId`. A masking policy covers emails, phone numbers, tokens and anything named like a secret. Standard fields and searches: `/ai-kit:splunk`.
- **Tracing and RUM:** Splunk APM for the APIs and Splunk RUM for the Angular apps. RUM links to APM through `Server-Timing` (`/ai-kit:splunk`).
- **Health:** `/health/live` (process only; the liveness probe) and `/health/ready` (dependencies: DB2 reachable, Kafka producer ready, DynamoDB table describable, cached a few seconds; the readiness probe). Bodies show the status word only, never connection details.
- **Errors:** `IExceptionHandler` → ProblemDetails; no stack traces outside Development.
- **Metrics:** OpenTelemetry (ASP.NET Core, HttpClient, runtime) exported as the platform expects; Kafka consumer lag and DLQ depth; Lambda errors, throttles, duration and iterator age.

## Read-only diagnostics
| Where | Commands |
|---|---|
| Splunk (start here) | Bounded SPL searches on the structured index (errors by template, 5xx by route, one `trace_id`) and on the raw index (crash loops). APM service map and traces, RUM errors. Use the Splunk MCP server if it is enabled; otherwise give the user the SPL. See `/ai-kit:splunk` |
| OpenShift | `oc get pods -n <ns>`, `oc describe pod`, `oc logs deploy/<app> --since=30m`, `oc get events --sort-by=.lastTimestamp`, `oc rollout history deploy/<app>` |
| Lambda | `aws logs tail /aws/lambda/<fn> --since 30m`, `aws lambda get-function-configuration`, `aws cloudwatch get-metric-statistics` (Errors, Throttles, IteratorAge) |
| DynamoDB | `aws dynamodb describe-table`, `describe-continuous-backups` |
| Kafka | the team's lag dashboard, or `kafka-consumer-groups --describe --group <g>` (read-only) |
| Pipelines | `az pipelines runs list --top 5`, `gh run list` |

## Incident runbook (summary; full text in `docs/runbooks/incident.md`)
1. **Triage (read-only, 5 minutes):** Splunk first (errors by type, 5xx by route, the raw index for crash loops, APM and RUM error rates; `/ai-kit:splunk`), then health endpoints, pod status and events, logs filtered by trace ID, Lambda errors, consumer lag, recent deploys. Classify: down / degraded / data issue / security.
2. **Stabilise:** if a deploy caused it, redeploy the previous release (pipeline) or `oc rollout undo` (the user agrees first); capacity issues are the user's call.
3. **Communicate:** a short status to the user and the team's channel (the user posts).
4. **Fix:** `fix-bug` with a failing test; release.
5. **Review:** a postmortem in `docs/runbooks/incidents/YYYY-MM-DD-slug.md` (timeline, cause, actions).
Security incident: secrets are rotated by their owners (the user decides); review the logs; tell the user immediately.

## Backups and restores
- DynamoDB: point-in-time recovery on (Terraform); a restore creates a new table and is the user's decision.
- DB2: owned by the DBA team; agents never restore, export or query it. Prepare the request for the DBA when needed.
- S3 and other stores: versioning and lifecycle in Terraform.
- Restores are **user-only**; Claude prepares the steps (use `references/runbook-template.md`) and verifies afterwards.
