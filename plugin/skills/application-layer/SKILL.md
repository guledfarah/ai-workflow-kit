---
name: application-layer
description: How to write use cases in a .NET Web API or Lambda. Covers the command/query + handler shape (MediatR or plain handlers, whichever the repo uses), pipeline behaviours for validation and logging, FluentValidation, Result<T>, authorization and ownership inside handlers, screen-shaped DTOs for the Angular apps, mapping, pagination, caching and side effects through the outbox. Use when adding or changing anything in an Application project or wiring an endpoint or Lambda to a use case.
---
# Application layer

## Handler shape
```csharp
public sealed record ChangeAddressCommand(OrderId OrderId, AddressDto Address) : IRequest<Result>;

internal sealed class ChangeAddressHandler(IOrderRepository orders, IUnitOfWork uow, ICurrentUser user, TimeProvider time)
    : IRequestHandler<ChangeAddressCommand, Result>
{
    public async Task<Result> Handle(ChangeAddressCommand cmd, CancellationToken ct)
    {
        var order = await orders.GetAsync(cmd.OrderId, ct);
        if (order is null || order.CustomerId != user.CustomerId)
            return Error.NotFound("Order.NotFound");                    // ownership: 404, never 403
        var address = Address.Create(cmd.Address);
        if (address.IsFailure) return address.Error;
        var r = order.ChangeAddress(address.Value, time.GetUtcNow());
        if (r.IsFailure) return r;
        await uow.SaveChangesAsync(ct);                                 // + outbox (OrderAddressChanged → Kafka)
        return Result.Success();
    }
}
```
- Use the mediator the repo already uses (MediatR, a source-generated mediator, or plain injected handlers). Don't introduce one in a repo that has none; that's an `architect` question and an ADR.
- Requests are named `…Command` (changes state) or `…Query` and return `Result` / `Result<T>`. Endpoints and Lambda functions are thin: bind, send, map the result (`dotnet-api`, `aws-lambda`).
- Behaviours: logging (request type, duration, outcome code; never the request body), then validation (short-circuits with a validation error carrying property names and codes, never attempted values).
- Handlers are `internal sealed`; `CancellationToken` last; no static state.

## Commands and queries
- `record` types carrying **only user-editable fields**. The handler derives owner, status, timestamps and IDs (overposting).
- Queries return DTOs shaped for the screen (`OrderSummaryDto`), never entities or DB2 row types. Keep field names stable: they are the Angular app's contract (`dotnet-api` → OpenAPI).
- Pagination: `PageRequest(Page, Size)` clamps `Size` (e.g. 1..100); results `PagedList<T>(Items, Page, Size, Total)` or keyset `(Items, NextCursor)`, which is what DynamoDB and large DB2 tables want.

## Validation
FluentValidation per command; limits from the BRs and spec ACs. Error codes are stable keys (`Order.Address.PostcodeInvalid`) that the API maps to ProblemDetails `errors` and the Angular form maps to controls.

## Results
`Result` / `Result<T>`; `Error(Code, Message, Kind)` with `Kind ∈ Validation | NotFound | Forbidden | Conflict | Unexpected`. The API maps `Kind` to 400/404/403/409/500.

## Authorization
- `ICurrentUser` from the validated token: `UserId`, roles or scopes, tenant/customer.
- Endpoint policies **and** handler checks (defence in depth). Ownership: load by the current user's key or compare the aggregate's owner; never trust an ID from the request for ownership.

## Mapping
Manual `ToDto()` extension methods next to the DTO, or a source-generated mapper (Mapperly) for wide types. Avoid runtime reflection mappers.

## Caching
`HybridCache` or `IMemoryCache` for read-mostly reference data with explicit invalidation; never cache per-user authorization results. Reference data owned by the C++ apps in DB2 can change underneath you: short TTLs, not invalidation.

## Side effects
Emails, Kafka events and calls to other services happen through domain events → outbox in the same transaction (`kafka-messaging`). Handlers don't publish to Kafka directly unless the repo has no transactional store (Lambda + DynamoDB: use a conditional write plus DynamoDB Streams, or an idempotent publish; see `dynamodb`, `aws-lambda`).
