---
paths:
  - "**/*Db2*/**"
  - "**/*Db2*.cs"
  - "**/*.sql"
  - "docs/data/db2/**"
---
# DB2 rules
- **No database access and no schema changes.** Never connect to DB2; never write DDL, migrations, `EnsureCreated` or schema-changing code. The schema is owned by the DBA and shared with the legacy C++ apps.
- **Schema source:** `docs/data/db2/<SCHEMA>.<TABLE>.sql`. If a table you need isn't there, ask the user for its DDL (columns, keys, indexes) and save it with their OK. Never guess a column, type or length.
- A card that needs a new column, table or index stops and lists the change for the DBA.
- Parameterised SQL only; explicit column lists, no `SELECT *`; no string-built SQL, even for sort columns (use an allow-list).
- State the isolation level (CS by default, UR only for reads that tolerate dirty data); keep transactions short; check a version or timestamp column on updates; retry SQLCODE -911/-913 with backoff.
- Keyset paging with `FETCH FIRST n ROWS ONLY`; filters and sorts backed by an index in the saved DDL.
- Map types explicitly: trim `CHAR` padding, keep `DECIMAL` scale, convert `TIMESTAMP` to `DateTimeOffset` UTC with the agreed zone, respect the CCSID, and tell NULL from blank.
