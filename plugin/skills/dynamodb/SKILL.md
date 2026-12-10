---
name: dynamodb
description: Design and use DynamoDB tables from .NET services and Lambdas. Covers access-patterns-first design, single-table vs per-entity tables, partition and sort keys, GSIs, conditional writes and optimistic locking, idempotency keys, TTL, pagination with LastEvaluatedKey, transactions, Streams, capacity modes, tables defined only in Terraform, and tests with DynamoDB Local or LocalStack. Use when adding or changing a table, key, GSI or DynamoDB query, or reviewing DynamoDB code.
---
# DynamoDB

## Design: access patterns first
1. List every access pattern in the spec's data section: "get order by id", "list a customer's orders by date, newest first", "find orders by status for a day".
2. Choose keys so each pattern is one `GetItem` or one `Query` (never `Scan` in a request path): e.g. `PK = CUSTOMER#<id>`, `SK = ORDER#<yyyy-mm-ddThh:mm:ssZ>#<orderId>`.
3. Add a GSI only for a pattern the base keys can't serve; project only the attributes it needs. Watch for hot partitions (a low-cardinality GSI key such as `status` alone).
4. Single-table design when the entities are read together; a table per bounded context otherwise. Follow the repo's ADR.
Tables, GSIs, TTL, PITR, encryption and autoscaling are defined **only in Terraform** (`terraform`). A table or GSI change makes the card tier L.

## Code (.NET)
- `AWSSDK.DynamoDBv2` low-level client or the document/object-persistence model, matching the repo; one repository per aggregate in Infrastructure.
- Writes that must not overwrite: `ConditionExpression = "attribute_not_exists(PK)"`. Updates use optimistic locking (`version` attribute with a condition); `ConditionalCheckFailedException` → Conflict.
- **Idempotency:** writes triggered by messages or retries carry an idempotency key (message ID) stored with a TTL; a repeated key is a no-op (`aws-lambda`, `kafka-messaging`).
- `TransactWriteItems` only for small multi-item invariants (≤ 100 items; costs double).
- Pagination: return `LastEvaluatedKey` as an opaque, encoded cursor; never expose raw keys to the Angular app.
- TTL for expiring data (sessions, idempotency keys); TTL deletion is lazy, so filter expired items on read where it matters.
- Streams → Lambda for projections and outbox-style publishing to Kafka; consumers are idempotent.
- Retries: the SDK's standard retry mode; handle `ProvisionedThroughputExceededException` and `ThrottlingException` with backoff.
- No PII in keys (keys show up in logs and metrics).

## Tests
- Integration tests against DynamoDB Local or LocalStack (Testcontainers), creating the table from the same definition Terraform uses (or a test helper kept in step).
- One test per access pattern and per conditional-write rule.

## Review checklist (db-specialist)
Every access pattern mapped to a key or GSI · no Scan in request paths · conditions on create/update · idempotency for message-driven writes · cursor opaque · GSI projections minimal · PITR and encryption on in Terraform · no PII in keys.
