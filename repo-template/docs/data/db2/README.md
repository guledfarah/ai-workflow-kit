# DB2 schemas (reference only)

DB2 is shared with the legacy apps and owned by the DBA team. **Agents never connect to DB2 and never write migrations or DDL.** This folder holds the DDL the user provided, so later sessions don't ask again.

- One file per table: `<SCHEMA>.<TABLE>.sql` (e.g. `ORD.ORDERS.sql`), holding `CREATE TABLE`, keys and indexes, exactly as provided. **No data, no sample rows.**
- First line: a comment with the source and date, e.g. `-- Provided by <who> from the DBA's DDL export, YYYY-MM-DD`.
- When code needs a table that isn't here, the agent asks the user for the DDL (columns, types, nullability, keys, indexes) and saves it with their OK. Columns are never guessed.
- A card that needs a schema change stops: the agent writes the request for the DBA (table, change, reason, the legacy programs that use the table) and offers to post it on the card.

## Tables
| Table | Used by this repo | Access | Legacy readers and writers | DDL |
|---|---|---|---|---|
| `ORD.ORDERS` | order queries | read | legacy order entry (writes) | `ORD.ORDERS.sql` |
