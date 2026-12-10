# Legacy business rules

What the C++ system does, as rules the new code must keep, change or drop. IDs are permanent: never renumber; mark a dropped rule Drop instead of deleting it. Evidence is a `path:line` in the legacy repo.

**Decision:** Keep · Change (say how) · Drop (say why) · Decision needed (name the spec).

| ID | Area | Rule | Evidence | Decision | Spec / card |
|---|---|---|---|---|---|
| BR-001 | Orders | An order number is 10 digits, zero-padded, unique per region. | `src/orders/order_rules.cpp:120` | Keep | 010 |
| BR-002 | Orders | Orders over the credit limit are held for review, not rejected. | `src/orders/order_rules.cpp:212` | Decision needed | 010 |
