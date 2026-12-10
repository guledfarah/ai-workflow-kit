# Writing acceptance criteria

## Shape
```
AC-040-03 — A customer changes the delivery address of an open order
Given customer "Dana" with order 1001 in status Open
When she changes the delivery address and saves
Then order 1001 shows the new address
And its status stays Open
And an OrderAddressChanged v1 event is published with the order id (BR-012)
```
- ID: `AC-<spec number>-<two digits>`, stable forever. Card ACs (from `implement-card`) use `<card id>-<two digits>`, e.g. `AB1234-01`.
- Tests carry the full ID: `[Trait("AC", "AC-040-03")]` in C#; the test name starts with it in Angular: `it('AC-040-03 shows the new address', …)`. `kit-check-slice` looks for exactly these.
- One behaviour per AC; name the actor and the precondition; observable outcomes only (UI, HTTP response, stored row, published event).
- Include the **negative** cases: unauthorised role, invalid input, concurrency conflict, missing resource, duplicate message.

## Authorization matrix example
| Action | Anonymous | Customer | Owner of the order | Support agent | Admin |
|---|---|---|---|---|---|
| View order O | ✗ 401 | ✗ 404 | ✓ | ✓ (audited) | ✓ |
| Change address | ✗ 401 | ✗ 404 | ✓ while Open | ✗ 403 | ✓ (audited) |
| Cancel order | ✗ 401 | ✗ 404 | ✓ while Open | ✓ | ✓ |

Answer 404, not 403, where revealing that a resource exists would leak data.

## Contract ACs
```
AC-040-07 — The order API stays backward compatible
Given a client built against GET /api/v1/orders/{id} before this change
When it reads an order
Then every field it knew is present with the same type and meaning
And new fields are optional
```
```
AC-040-08 — The consumer is idempotent
Given an OrderPlaced v2 event that was already processed
When the same event (same event id) arrives again
Then no second shipment is created and the offset is committed
```

## Security must-not-regress pattern
```
AC-040-90 — Posted ownership and status fields are ignored
Given a signed-in customer with an Open order
When they PUT an update including customerId=<another customer> and status=Shipped
Then the order's owner and status are unchanged
And another customer's order cannot be modified
```
Reserve `AC-NNN-90..99` for security must-not-regress criteria.

## UX acceptance criteria
Quantified and testable with Playwright: "From /orders, a customer finds order 1001 by typing '1001' and pressing Enter: at most 2 interactions, and the result count is announced through role=status."
