---
name: kafka-messaging
description: Produce and consume Kafka messages from .NET services and Lambdas. Covers topic naming and ownership, versioned message contracts with Schema Registry compatibility, the event catalog, the transactional outbox, idempotent consumers, keys and ordering, retries, DLQ and poison messages, Confluent.Kafka configuration, MSK event sources, and Testcontainers tests. Use when adding or changing a topic, message contract, producer or consumer, or reviewing messaging code.
---
# Kafka messaging

## Contracts
- Topic names: `<domain>.<entity>-<events|commands>.v<major>` (e.g. `orders.order-events.v1`), or the team's convention if one exists.
- Every topic has **one owning service** and an entry in `docs/architecture/event-catalog.md`: owner, key, schema and its location, compatibility mode, retention, consumers (from `system-map.md`).
- Message schemas (Avro, JSON Schema or Protobuf, as the Schema Registry setup uses) live in the owner's repo (`contracts/events/`) or a shared contracts package (`shared-packages`). Compatibility **BACKWARD** (or the team's default): add optional fields with defaults; never remove or retype a field or reuse a name. A breaking change is a new topic version (`.v2`), dual-published until every consumer moves. A new topic or a breaking change makes the card tier L.
- Message envelope: `messageId` (GUID), `type`, `occurredAt` (UTC), `correlationId`, `producer`, plus the payload. No PII beyond what consumers need; never secrets.

## Producing
- **Transactional outbox:** write the message to an outbox table in the same transaction as the state change; a relay publishes and marks it sent. (DB2 tables are the DBA's: if the service writes state to DB2 and has no outbox table, raise the DBA request; until then, use the pattern the spec agrees.) For DynamoDB, Streams → Lambda publishes.
- Confluent.Kafka producer: `EnableIdempotence = true`, `Acks = All`, a key that defines ordering (the aggregate ID). One producer per process (singleton), flushed on shutdown.
- Never publish inside a DB2 transaction or before the commit.

## Consuming
- **Idempotent by design:** record processed `messageId`s (with TTL) or make the handler naturally idempotent (upserts with version checks). Kafka delivers at least once.
- Commit offsets after processing (`EnableAutoCommit = false` or `EnableAutoOffsetStore = false` + `StoreOffset` after success).
- Errors: transient → bounded retry with backoff (in-process, or a retry topic); permanent/poison → DLQ topic `<topic>.dlq` with the error and original headers, then continue. Never block a partition forever.
- Run as a `BackgroundService` with graceful shutdown (close the consumer to leave the group cleanly); scale with partitions, not threads, unless ordering per key is preserved.
- Lambda with an MSK or self-managed Kafka event source: batch handling with partial failure reporting (`aws-lambda`).
- Consumer lag and DLQ depth are monitored (`operations`).

## Security
SASL/SCRAM or mTLS as the cluster requires; credentials from platform secrets; ACLs per service (produce to owned topics, consume from subscribed ones only).

## Tests
- Contract tests: serialise a sample per message version and check it against the schema; a compatibility check against the registered schema in CI if available.
- Integration: Testcontainers Kafka (and the Schema Registry image if used): produce → consume → assert state; a duplicate delivery is a no-op; a poison message lands in the DLQ.
