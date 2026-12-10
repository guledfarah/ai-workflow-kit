# Conventions

Only what this repo does differently from, or in addition to, the kit's rules. Delete a section that has nothing to add.

## Solution layout
<e.g. `src/MyApp.Domain`, `src/MyApp.Application`, `src/MyApp.Infrastructure`, `src/MyApp.Api`; `web/` for the Angular app; `tests/<Project>.Tests`.>

## Naming
<e.g. commands `PlaceOrder` + `PlaceOrderHandler`; Angular feature folders `web/src/app/<feature>/`; NgRx feature key = folder name.>

## Errors and results
<e.g. handlers return `Result<T>`; the API maps failures to ProblemDetails with field errors.>

## Logging
<e.g. structured Serilog, no PII in message templates, correlation ID from the gateway header.>

## Observability (Splunk)
`/ai-kit:splunk` reads these values. Fill them in once, after checking one real event.
- Structured logs: `index=<structured-index> sourcetype=<structured-sourcetype>` <e.g. the "CIF" structured sourcetype>. App JSON at the top level, or nested under `<json-field>`.
- Raw container output: `index=<raw-index>` <sourcetype>. Namespace, pod and container fields: `<namespace-field>`, `<pod-field>`, `<container-field>`.
- Lambda logs: `index=<lambda-index>`, forwarded by <the team's forwarder>.
- Trace fields: `trace_id`/`span_id`, added by <the shared enricher | a Splunk field alias>.
- APM: realm `<realm>`, `service.name` = <rule>, `deployment.environment` values <dev, test, prod>.
- RUM: realm `<realm>`, application names <…>. The RUM token comes from <environment file | pipeline variable>. Source maps are uploaded by <pipeline>.
- Log Observer Connect: <set up | not yet>. Field mapping: <…>.
- Splunk MCP server: <off | on, read-only role `<role>`>.

## Feature toggles
<Where toggles live and how they are named and removed.>
