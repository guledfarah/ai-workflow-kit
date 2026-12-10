---
name: aws-lambda
description: Build .NET Lambda functions. Covers handler shape (Lambda Annotations or a plain handler), keeping handlers thin over the Application layer, dependency injection and cold starts (ReadyToRun, SnapStart, Native AOT trade-offs), idempotency, event sources (API Gateway, SQS, DynamoDB Streams, MSK/Kafka, EventBridge) with partial batch failures, timeouts and memory, least-privilege IAM, configuration from SSM or Secrets Manager, Powertools logging and metrics, packaging and deployment through Terraform, and tests. Use for any Lambda code, configuration or review.
---
# AWS Lambda (.NET)

## Shape
- `Amazon.Lambda.Annotations` (source-generated handlers + DI) or a plain `FunctionHandler`, matching the repo.
- The handler is thin: parse the event → `sender.Send(command, ct)` (`application-layer`) → map the result. Business rules stay in Domain/Application so they're testable without Lambda.
- Build the service provider once per execution environment (static/constructor), not per invocation. Reuse SDK clients and `HttpClient`.
- Pass a `CancellationToken` that fires a little before `context.RemainingTime` runs out.

## Cold start and runtime
- Managed .NET 10 runtime (`dotnet10`) where the account offers it, otherwise a container image or custom runtime per the team's ADR.
- ReadyToRun + trimming is the default trade-off; SnapStart if enabled for .NET in the region; Native AOT only when cold start matters and every dependency is AOT-safe (System.Text.Json source generators, no reflection-heavy libraries).
- Memory sized by measurement (it also sets CPU); timeouts below the event source's visibility timeout.

## Event sources
| Source | Rules |
|---|---|
| API Gateway / Function URL | Same API rules as `dotnet-api` (validation, ProblemDetails, auth by authorizer or JWT) |
| SQS | Return `SQSBatchResponse` with failed message IDs (partial batch failure on); DLQ with `maxReceiveCount`; visibility timeout ≥ 6 × function timeout |
| DynamoDB Streams | Partial batch failure via `StreamsEventResponse`; bisect on error; `maximumRetryAttempts` + on-failure destination; idempotent (`dynamodb`) |
| MSK / Kafka | Batch per partition; idempotent consumer; failures to an on-failure destination (`kafka-messaging`) |
| EventBridge / schedule | Idempotent; tolerate duplicate and late events |

**Every handler is idempotent** (an idempotency key from the event, stored with a TTL, e.g. Powertools Idempotency with DynamoDB).

## Security and configuration
- One IAM role per function with only the actions and resources it uses (specific table ARNs, specific topics/queues); no `*`. Defined in Terraform; `platform-reviewer` reviews.
- Configuration from environment variables set by Terraform; secrets from Secrets Manager or SSM SecureString at startup (cached), never in environment variables in plain text or in tfvars.
- VPC only when the function must reach private resources (DB2, MSK); then mind ENI and NAT costs and cold start.

## Observability
Powertools for AWS Lambda (.NET): structured logging with the correlation ID, metrics (EMF), tracing (X-Ray) as the team uses. No PII or event bodies in logs.
Logs reach Splunk from CloudWatch Logs through the team's forwarder. Check which index and fields it uses and record them in `conventions.md` (Observability). Log the same `service`, `env`, `version` and `trace_id` fields as the APIs, so one search covers both (`/ai-kit:splunk`).

## Packaging and deployment
- Build in the pipeline (`dotnet lambda package` or `dotnet publish` to a zip/image); Terraform deploys (`aws_lambda_function`, aliases and versions for safe rollout). Agents never run `aws lambda update-function-code` (`guard-platform` asks).
- Rollback = point the alias at the previous version (pipeline or a user-approved command).

## Tests
- Unit-test the Application handlers; test the Lambda handler with `TestLambdaContext` and sample events (stored under `tests/events/`).
- Integration with LocalStack where the team uses it; an idempotency test that delivers the same event twice.
