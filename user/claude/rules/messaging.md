---
paths:
  - "**/*Kafka*/**"
  - "**/*Kafka*.cs"
  - "**/*Messaging*/**"
  - "contracts/events/**"
  - "docs/architecture/event-catalog.md"
---
# Messaging rules
- Topic names `<domain>.<entity>-events.v<N>`; one owning service per topic; every topic in `docs/architecture/event-catalog.md` with owner, key, schema, compatibility and consumers.
- Schemas in the registry (or `contracts/events/`) with BACKWARD compatibility; a breaking change is a new `.v<N+1>` topic run side by side (tier L).
- Events tied to a state change go through the outbox in the same transaction; never publish inside a handler before commit.
- Producers: idempotence on, `acks=all`, the aggregate ID as the key.
- Consumers are idempotent (dedupe by event ID), store offsets only after processing, retry with backoff, then send to `<topic>.dlq` with the error; one poison message never blocks a partition.
- No PII in keys or headers; minimise PII in payloads. SASL or mTLS with ACLs per service.
- Contract tests for every produced and consumed schema; integration tests against Testcontainers Kafka.
