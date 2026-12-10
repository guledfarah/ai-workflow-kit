---
paths:
  - "src/*.Application/**"
  - "src/*.Api/**"
  - "tests/*.Application.Tests/**"
  - "tests/*.UnitTests/**"
---
# Application and API rules
- Feature folders: `Features/<Area>/<UseCase>/{Command|Query}.cs, Validator.cs, Handler.cs`. One use case per folder. Follow the repo's mediator choice (MediatR, a source-generated mediator or plain handlers); don't introduce a second one.
- Handlers return `Result<T>`; the API maps it to HTTP and ProblemDetails in one place. Validation runs in the pipeline, not by hand.
- **Commands contain only user-editable fields.** Never accept owner IDs, status, approval flags, timestamps or IDs of owned resources from the client; derive them from `ICurrentUser` and the aggregate.
- **Authorise inside the handler** through `ICurrentUser`; the endpoint policy is a second check, the Angular guard only a convenience. Return not-found rather than forbidden where existence would leak.
- Ports only (interfaces): repositories, `IUnitOfWork`, `I*Queries`, `IEventPublisher`/outbox, `ICurrentUser`, `TimeProvider`. No DB2, DynamoDB, Kafka or AWS SDK types here.
- Pass `CancellationToken` through every async call; no `.Result` or `.Wait()`.
- API: OpenAPI is the contract (additive changes only, otherwise a new version); page sizes capped; rate limits on sensitive endpoints; health checks at `/health/live` and `/health/ready`.
