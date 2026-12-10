# Domain model

The aggregates this repo owns, their invariants and the events they raise. Terms come from `docs/product/glossary.md`. Keep it to what code reviewers need; the code is the detail.

## <Aggregate> (e.g. Order)
- **Identity:** <OrderId, a GUID or the legacy order number>
- **Owned by:** this repo; persisted in <DB2 `ORD.ORDERS` (read/write) | DynamoDB `<table>`>
- **Invariants:**
  - <An order has at least one line.>
  - <A cancelled order can't be changed.>
- **State transitions:** <Draft → Placed → Shipped | Cancelled>
- **Events raised:** <`OrderPlaced`, `OrderCancelled` → `orders.order-events.v1`>
- **Business rules:** <BR-### from `docs/legacy/business-rules.md`>
