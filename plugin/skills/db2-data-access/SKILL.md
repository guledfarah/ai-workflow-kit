---
name: db2-data-access
description: Write .NET data-access code against an IBM DB2 database that is shared with legacy C++ applications and owned by a DBA team. Agents never connect to DB2 and never write migrations or DDL; table schemas come from docs/data/db2/ or from the user. Covers the schema-source procedure, the IBM .NET provider with Dapper or EF Core mapped to existing tables, parameterised SQL, isolation levels and locking alongside the C++ writers, pagination, DB2 type traps (CHAR padding, DECIMAL, TIMESTAMP, codepages, NULL vs blank) and testing without a real DB2. Use for any code or review touching DB2.
---
# DB2 data access

**DB2 is shared with the legacy C++ apps and its schema is not ours.** Agents:
- never connect to DB2, run SQL against it, or ask for credentials;
- never write migrations, DDL, `EnsureCreated`, or EF `Migrate()` against DB2;
- never guess a column, type, length, key or index.

## Schema source (do this first)
1. Look in `docs/data/db2/<SCHEMA>.<TABLE>.sql` (DDL, indexes, keys; no data).
2. Not there? **Ask the user** for the DDL of the exact tables (`db2look -e -t <table>` output or the DBA's copy) and which legacy programs write them. With their OK, save it to `docs/data/db2/<SCHEMA>.<TABLE>.sql` with a header comment: source, date, and the writers. Never save sample data.
3. The work needs a schema change (new column, index, table)? **Stop.** Write the request for the DBA (what, why, the expected volume, the legacy impact) and offer to post it on the card. The code waits for the DBA's change.

## Access code
- Provider: `Net.IBM.Data.Db2` (Linux containers on OpenShift need the matching package, `Net.IBM.Data.Db2-lnx`, and its client licence as the team has set up).
- Dapper for most queries; EF Core with the IBM provider only if the repo already uses it, mapped to existing tables (`ToTable("ORDER_HDR", "ORDERS")`, explicit column names and types), with no migrations in the project.
- **Parameters only**: `@p` named or `?` positional per provider. No string-built SQL; dynamic `ORDER BY` only from an allow-list.
- Repositories live in Infrastructure and map rows to domain objects; row types never leave Infrastructure. Legacy codes (`'P'`, `'S'`) map to enums there.
- Connection strings come from the platform's secrets (`app-security`); never in `appsettings*.json`.

## Living with the C++ writers
- Keep transactions short; never hold a cursor or transaction across an HTTP call or a Kafka publish.
- Choose isolation deliberately: Cursor Stability (CS) for normal reads; Uncommitted Read (UR, `WITH UR`) only for reports that tolerate dirty data, and say so in a comment; Read Stability (RS) when the read must stay stable within the transaction.
- Optimistic concurrency on updates (`WHERE … AND UPDATED_TS = @expected`, or a version column if the table has one); 0 rows updated → Conflict.
- Retry deadlocks and lock timeouts (SQLCODE -911 / -913) with a bounded, jittered retry (Polly) around the whole unit of work.
- Never change data the legacy apps own without the spec saying so; record which tables each service writes in `system-map.md`.

## Queries
- Pagination: `FETCH FIRST n ROWS ONLY` with keyset (`WHERE (KEY1, KEY2) > (@k1, @k2) ORDER BY KEY1, KEY2`); `OFFSET` only for small tables.
- Select explicit columns; no `SELECT *` (the C++ side can add columns).
- Check the DDL's indexes for every `WHERE` and `ORDER BY`; if none fits, raise it with the DBA rather than shipping a table scan. `db-specialist` reviews.

## Type traps
| DB2 | Trap | Do |
|---|---|---|
| `CHAR(n)` | Right-padded with blanks | `TrimEnd()` on read; pad or compare with `RTRIM` as the legacy code does |
| `DECIMAL(p,s)` | Precision loss with `double` | `decimal` everywhere |
| `TIMESTAMP` | No time zone; legacy may store local time | Document the zone per table; convert at the boundary to `DateTimeOffset` UTC |
| `DATE` / `TIME` | Sentinels such as `0001-01-01` | Map sentinels to null explicitly |
| CCSID / EBCDIC | Non-ASCII characters and lengths in bytes | Check the column CCSID; validate lengths in bytes when the C++ side does |
| NULL vs blank | Legacy writes `' '` for "none" | Treat both as empty where the BR says so |
| `SMALLINT` flags | `0/1` or `'Y'/'N'` | Map to `bool` in one place |

## Tests
- Agents never run tests against a real DB2. Use the team's existing DB2 test fixture if the repo has one (the user runs it), otherwise repository tests behind an interface with fakes, plus SQL tests that assert the SQL text and parameters.
- Mapping tests per type trap above, with the DDL's lengths.
