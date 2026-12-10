# .NET APIs: Splunk APM and log correlation

Use the team's shared logging and telemetry package if there is one. Change the package, not each API (`/ai-kit:shared-packages`).

## Tracing
- Instrument with the **Splunk Distribution of OpenTelemetry .NET**, or with the OpenTelemetry SDK and an OTLP exporter to the platform's collector, whichever the team already uses. Don't mix them in one service.
- Set `OTEL_SERVICE_NAME`, `OTEL_RESOURCE_ATTRIBUTES=deployment.environment=<env>,service.version=<version>` in the OpenShift Deployment, not in `appsettings.json`. The values match the log fields `service`, `env` and `version`.
- Instrument ASP.NET Core, HttpClient and the Kafka client, plus the DB2 and DynamoDB clients if the distribution supports them. Kafka producers carry `traceparent` in the message headers, and consumers continue the trace from it.
- **No PII in span names or attributes.** Use route templates, not raw paths. Don't capture SQL parameter values, or request and response bodies or headers.

## Log ↔ trace correlation
Log Observer Connect and the SPL cookbook join on `trace_id` and `span_id`. Serilog 3.1+ records the current `Activity`'s IDs, and the compact JSON formatter writes them as `@tr` and `@sp`. Add the names Splunk expects with a small enricher:
```csharp
public sealed class TraceIdEnricher : ILogEventEnricher
{
    public void Enrich(LogEvent logEvent, ILogEventPropertyFactory factory)
    {
        if (logEvent.TraceId is { } traceId)
            logEvent.AddPropertyIfAbsent(factory.CreateProperty("trace_id", traceId.ToHexString()));
        if (logEvent.SpanId is { } spanId)
            logEvent.AddPropertyIfAbsent(factory.CreateProperty("span_id", spanId.ToHexString()));
    }
}
// .Enrich.With<TraceIdEnricher>()
//  .Enrich.WithProperty("service", serviceName).Enrich.WithProperty("env", env).Enrich.WithProperty("version", version)
```
Alternatively, Splunk admins can add a field alias (`@tr` AS `trace_id`) on the structured sourcetype. Pick one approach and record it in the conventions.

**Check the field names.** The Splunk docs show both `trace_id` and `trace.id`. Use the names in the team's Log Observer Connect field mapping and Related Content settings, and test the link from one trace to its logs before relying on it.

## Log Observer Connect (set up by Splunk admins, once)
- Splunk Observability Cloud connects to Splunk Enterprise through a service account that can read only the structured index.
- Entity-index mapping points each `service.name` and environment at `<structured-index>`, so APM's **Related Content** opens the matching logs.
- Field mapping maps `trace_id`, `span_id`, `service.name` and `deployment.environment` to your log fields (`trace_id`, `span_id`, `service`, `env`).
- Fallback: a global data link from APM that runs a Splunk search on `trace_id`.

## RUM ↔ APM: `Server-Timing`
- The Splunk .NET distribution adds `Server-Timing: traceparent;desc="00-<trace-id>-<span-id>-01"` and `Access-Control-Expose-Headers: Server-Timing` to responses. `SPLUNK_TRACE_RESPONSE_HEADER_ENABLED` controls this, and it is on by default.
- If the team uses the plain OTel SDK, add the header with a small middleware that writes it from `Activity.Current`.
- **CORS:** an Angular app on another origin can read the header only if the API's CORS policy exposes it:
  ```csharp
  policy.WithOrigins(allowedOrigins).WithExposedHeaders("Server-Timing");
  ```
  Without it, RUM can't link to APM, and no error tells you so. Add an integration test that sends an `Origin` header and checks `Access-Control-Expose-Headers`.
- The header carries trace IDs only, nothing personal. If a gateway or route in front of the API removes it, raise that with the platform team.

## ProblemDetails
Every error response carries `traceId` (the W3C trace ID). The Angular app shows it on the error state so that a user or a support person can quote it, and the trace ID leads to the logs (SPL §3) and the trace.
