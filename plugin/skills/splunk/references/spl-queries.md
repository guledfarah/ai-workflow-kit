# SPL cookbook

Replace each `<placeholder>` with the values in `docs/architecture/conventions.md` (Observability). Each search names its index and sourcetype, sets a time window, and summarises before it lists. If the collector nests the app's JSON, add `| spath input=<json-field>` straight after the first line.

Compact JSON field names start with `@`. Rename them once so later commands stay readable:
```
| rename "@t" as time, "@l" as level, "@mt" as template, "@x" as exception, "@tr" as tr, "@sp" as sp
| eval level=coalesce(level, "Information")
```

## 1. Errors by type, one service
```
index=<structured-index> sourcetype=<structured-sourcetype> service=<service> env=<env> earliest=-30m
| rename "@l" as level, "@mt" as template, "@x" as exception
| search level IN ("Error", "Fatal")
| eval first_line=mvindex(split(exception, "\n"), 0)
| stats count, latest(_time) as last_seen by template, first_line
| sort - count
| head 20
```

## 2. 5xx rate and latency by route
```
index=<structured-index> sourcetype=<structured-sourcetype> service=<service> env=<env> earliest=-30m route=*
| stats count, count(eval(status>=500)) as errors, perc95(elapsed_ms) as p95_ms by method, route
| eval error_pct=round(100*errors/count, 2)
| sort - errors
| head 20
```
Compare it with the same window yesterday: `earliest=-1d@m-30m latest=-1d@m`.

## 3. One request end to end
```
index=<structured-index> sourcetype=<structured-sourcetype> trace_id=<trace-id> earliest=-24h
| rename "@l" as level, "@mt" as template
| table _time, service, level, template, route, status, elapsed_ms
| sort _time
```
If `trace_id` isn't there yet, search `"@tr"="<trace-id>"` the same way. Then open the trace in APM, which you can reach from the trace ID.

## 4. Raw container output (crash loops, startup failures)
```
index=<raw-index> <namespace-field>=<namespace> <container-field>=<container> earliest=-30m
| rex field=_raw "(?<exception_type>[A-Za-z0-9_.]+Exception)"
| stats count, latest(_time) as last_seen by <pod-field>, exception_type
| sort - count
```
The field names depend on the collector. OpenShift log forwarding usually writes `kubernetes.namespace_name`, `kubernetes.pod_name` and `kubernetes.container_name`. A Splunk OTel collector writes `k8s.namespace.name`, `k8s.pod.name` and `k8s.container.name`. Check one event and record what you find in the conventions.

## 5. What changed: errors before and after a deploy
```
index=<structured-index> sourcetype=<structured-sourcetype> service=<service> env=<env> earliest=-6h
| rename "@l" as level
| search level IN ("Error", "Fatal")
| timechart span=10m count by version
```

## 6. Kafka consumers
```
index=<structured-index> sourcetype=<structured-sourcetype> service=<service> env=<env> earliest=-1h (topic=* OR consumer_group=*)
| rename "@l" as level, "@mt" as template
| search level IN ("Warning", "Error", "Fatal")
| stats count by topic, consumer_group, template
```

## Don't
- `index=*`, all-time searches, or `| table _raw` over user data.
- `| collect`, `| outputlookup`, `| sendemail`, `| delete`, `| script`, or any command that writes or sends.
- Pasting raw events into chat, cards or PRs. Give counts, templates and exception types instead.
