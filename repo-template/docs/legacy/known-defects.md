# Known legacy defects

Behaviour of the C++ system that must **not** be ported. `SEC-##` are security issues: each gets a must-not-regress acceptance criterion (`-90..99`) and test in the spec that replaces it. `DEF-##` are functional defects.

## Security
| ID | Defect | Evidence | Impact | Control in the new code | Spec / AC |
|---|---|---|---|---|---|
| SEC-01 | <SQL built by string concatenation from user input> | `src/orders/order_search.cpp:88` | <injection into DB2> | Parameterised queries only | AC-010-90 |

## Functional
| ID | Defect | Evidence | Behaviour to have instead | Spec / card |
|---|---|---|---|---|
| DEF-01 | <Totals rounded per line, so they can differ from the invoice by a cent> | `src/orders/order_total.cpp:41` | Round once on the order total | 010 |
