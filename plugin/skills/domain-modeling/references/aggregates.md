# Aggregate outlines

Keep a short outline per aggregate in the repo's `docs/architecture/domain-model.md` (or here, in a fork of the kit), so agents don't re-derive it. Example:

## Order
- Fields: `Id`, `OrderNumber` (legacy format), `CustomerId`, `Status`, `ShippingAddress` (`Address`), `Lines` (`OrderLine[]`), `Total` (`Money`), `PlacedAt?`, `ShippedAt?`, `CreatedAt`, `UpdatedAt`.
- Children: `OrderLine(Sku, Quantity > 0, UnitPrice: Money)`.
- Methods: `Create`, `AddLine`, `RemoveLine`, `ChangeAddress`, `Place`, `Ship(trackingRef)`, `Cancel(reason)`.
- Invariants: at least one line to place (BR-020); address locked once shipped (BR-021); total = Σ lines, same currency (BR-022).
- Persistence: DB2 `ORDERS.ORDER_HDR` + `ORDERS.ORDER_LINE` (DDL in `docs/data/db2/`); status codes `D/P/S/X` mapped in Infrastructure.
- Events: `OrderPlaced`, `OrderAddressChanged`, `OrderShipped`, `OrderCancelled` → topic `orders.order-events.v1`.

## Template
```
## <Aggregate>
- Fields:
- Children:
- Methods:
- Invariants (BR-###):
- Persistence (DB2 table / DynamoDB table + key):
- Events → topic:
```
