# Event catalog

Every Kafka topic this system produces, with one owning repo each. The owner updates its row in the same PR as the change; consumers are taken from `system-map.md`. Topic names follow `<domain>.<entity>-events.v<N>`; a breaking change is a new `v<N+1>` topic run in parallel until consumers move.

| Topic | Owner | Key | Schema (location) | Compatibility | Retention | Consumers |
|---|---|---|---|---|---|---|
| `orders.order-events.v1` | orders-api | `orderId` | Schema Registry subject `orders.order-events.v1-value` (`contracts/events/order-event.v1.avsc`) | BACKWARD | 7 days | orders-lambdas |

## Event types on a topic
| Topic | Event type | Since | Notes |
|---|---|---|---|
| `orders.order-events.v1` | `OrderPlaced` | v1 | |
| `orders.order-events.v1` | `OrderCancelled` | v1 | |
