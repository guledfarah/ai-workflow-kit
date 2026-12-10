# Incident runbook

For an outage, error spike or data problem in production. A person leads; agents help with read-only diagnostics (`/ai-kit:operations`) and never change production without the lead's go.

## 1. Declare
- Name a lead. Note the start time (UTC) and the symptom in the team channel.
- Severity: **1** users can't complete a core task · **2** degraded or partial · **3** cosmetic or a workaround exists.

## 2. Look (read-only)
- Splunk, structured logs: errors by message template and 5xx by route for the service and env in the last 30 minutes, compared with yesterday. Follow one `trace_id` end to end. Searches: `/ai-kit:splunk`.
- Splunk, raw container output: crash loops and startup failures that happened before Serilog started.
- Splunk APM: the service map, error rate and latency per endpoint, and whether the change lines up with a `service.version`.
- Splunk RUM: front-end errors and slow routes per app version.
- OpenShift: `oc get pods`, `oc describe pod <pod>`, `oc logs <pod> --since=30m`, `oc get events --sort-by=.lastTimestamp`, `oc rollout history deploy/<name>`.
- Lambda: CloudWatch logs and metrics for the function; the event-source mapping state; DLQ depth.
- Kafka: consumer lag for the group; DLQ topic.
- Recent changes: the last deploys in the pipeline, `docs/ops/journal.md`, merged PRs.

## 3. Mitigate
Prefer the smallest reversible step: roll back the last deploy (`oc rollout undo` or redeploy the previous image through the pipeline), turn off a toggle, pause a consumer. Run it through the pipeline or by the lead; record it in `docs/ops/journal.md`.

## 4. Recover and verify
Health checks green, error rate back to normal, lag drained, DLQ reprocessed or triaged.

## 5. Follow up
Write `docs/runbooks/incidents/YYYY-MM-DD-slug.md`: timeline (UTC), impact, cause, what worked, and actions as cards. A bug gets `/ai-kit:fix-bug` with a failing test first. If a secret was exposed, rotate it first and say which.
