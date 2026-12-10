# Parity matrix

Every legacy capability and where it is on its way to the new system (strangler fig). A capability is **Retired** only when the legacy path is switched off and its golden-master tests pass against the new one.

**Status:** Not started · Shadow (new runs beside legacy, results compared) · Cut over (new serves, legacy on standby) · Retired

| Capability | Legacy entry point | New home | Rules | Status | Toggle |
|---|---|---|---|---|---|
| Place order | `src/orders/order_main.cpp:57` | orders-api `POST /orders`, orders-web | BR-001, BR-002 | Not started | `orders.place.new` |
