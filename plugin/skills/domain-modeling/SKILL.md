---
name: domain-modeling
description: How to model domain code in a .NET service. Covers aggregates and their invariants, status enums replacing legacy flags and magic codes, value objects, guard clauses returning Result, domain events (published through an outbox to Kafka), and passing time in from TimeProvider. Use when creating or changing entities, value objects, enums or business rules in a Domain project.
---
# Domain modeling

The Domain project has **no dependencies** (no EF, no DB2 provider, no Kafka, no AWS SDK). It encodes the business rules from `docs/legacy/business-rules.md` (cite `BR-###`) and is fully unit-tested. Persistence shape (DB2 columns, DynamoDB items) is mapped in Infrastructure, never leaked here. See `references/aggregates.md` for how to outline aggregates in a repo.

## Pattern
```csharp
public sealed class Order : AggregateRoot<OrderId>
{
    private readonly List<OrderLine> _lines = [];
    public CustomerId CustomerId { get; private set; }
    public OrderStatus Status { get; private set; } = OrderStatus.Draft;
    public Address ShippingAddress { get; private set; } = default!;
    public IReadOnlyList<OrderLine> Lines => _lines;

    public static Result<Order> Create(CustomerId customer, Address address, DateTimeOffset now) { … }

    public Result ChangeAddress(Address address, DateTimeOffset now)
    {
        if (Status is not (OrderStatus.Draft or OrderStatus.Placed))
            return Errors.Order.AddressLocked(Status);                 // BR-021
        ShippingAddress = address;
        Raise(new OrderAddressChanged(Id, now));
        return Result.Success();
    }
}
```
- **Status enums, not flags or codes.** The legacy `CHAR(1)` status (`'P'`, `'S'`, `'X'`) or a set of booleans becomes `OrderStatus { Draft, Placed, Shipped, Cancelled }`; the mapping to legacy codes lives in Infrastructure (DB2 is shared, so the codes the C++ apps write stay valid).
- **Value objects** validate once at construction and are immutable `record`s: `Address.Create(…)`, `Money(decimal Amount, Currency Currency)` (no `double` for money), `Email.Parse(string)`, `OrderNumber.Parse(string)` (the legacy format, zero-padding included).
- **Guard clauses** return `Result` errors for user-caused problems; throw only for programmer errors (`ArgumentNullException`).
- **Time:** methods take `DateTimeOffset now` (from `TimeProvider` in the handler). The domain never reads the clock. Store and compare in UTC.
- **Domain events** (`OrderPlaced`, `OrderAddressChanged`) are collected on the aggregate; Infrastructure writes them to an outbox in the same transaction and a relay publishes them to Kafka (`kafka-messaging`). Event payloads for Kafka are separate, versioned contract types, not the domain events themselves.
- Store what the user typed (trimmed, normalised whitespace); never HTML-encode in the domain.

## Tests
One test class per aggregate or value object; every BR gets at least one test named after it, e.g. `ChangeAddress_WhenShipped_IsRejected_BR021`. Status transition tables use `[Theory]` with every from/to pair.
