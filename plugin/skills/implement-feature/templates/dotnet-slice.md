# .NET API slice template

Names are examples; follow the repo's existing folders and naming.

```
src/MyApp.Domain/Orders/Order.cs                       aggregate: invariants, domain events
src/MyApp.Application/Orders/ChangeAddress/
    ChangeAddressCommand.cs                            only user-editable fields
    ChangeAddressHandler.cs                            loads, authorizes, calls the aggregate, saves, returns Result<T>
    ChangeAddressValidator.cs                          input rules (shared wording with the Angular form)
src/MyApp.Infrastructure/Db2/OrderQueries.cs            parameterised SQL against docs/data/db2/<SCHEMA>.<TABLE>.sql
src/MyApp.Infrastructure/Kafka/OrderEventsPublisher.cs  versioned event, key = aggregate id
src/MyApp.Api/Orders/OrdersEndpoints.cs                 route, policy, Result → HTTP, ProblemDetails
tests/MyApp.UnitTests/Orders/ChangeAddressHandlerTests.cs        [Trait("AC","AC-040-03")]
tests/MyApp.IntegrationTests/Orders/ChangeAddressApiTests.cs     WebApplicationFactory; auth matrix; AC-040-90
```

## Handler shape
```csharp
public sealed class ChangeAddressHandler(IOrderRepository orders, ICurrentUser user, TimeProvider clock)
{
    public async Task<Result<OrderDto>> Handle(ChangeAddressCommand cmd, CancellationToken ct)
    {
        var order = await orders.Find(cmd.OrderId, ct);
        if (order is null || !order.IsOwnedBy(user.Id)) return Result.NotFound();   // 404, not 403
        var changed = order.ChangeAddress(cmd.Address, clock.GetUtcNow());
        if (changed.IsFailure) return changed.Error;
        await orders.Save(order, ct);
        return order.ToDto();
    }
}
```

## Endpoint shape
```csharp
group.MapPut("/{id}/address", async (Guid id, ChangeAddressRequest body, ChangeAddressHandler h, CancellationToken ct)
        => (await h.Handle(new(id, body.Address), ct)).ToHttpResult())
     .RequireAuthorization("Customer")
     .WithName("ChangeOrderAddress");
```
The command is built from the route id and the user-editable body fields only; owner, status and timestamps come from the server.
