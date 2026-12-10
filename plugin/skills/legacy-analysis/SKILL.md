---
name: legacy-analysis
description: Mine the read-only legacy C++ system (the repo's legacy/ folder or a sibling repo read through kit-sibling) for business rules, data shapes, DB2 usage, message formats and defects in one area, and update docs/legacy/* with file:line citations, BR IDs and Keep/Change/Drop calls. Use before writing a spec for a migrated area, when a rule is unclear ("how does LegacyApp do X?"), or when the user runs /ai-kit:legacy-analysis <area>.
argument-hint: "<area>"
---
# Legacy analysis

**Goal:** capture *what* the legacy system does (rules, data, integrations) and *what is broken*, never *how* it's coded. The output is documentation in `docs/legacy/`, not code. Pair with `cpp-migration` for seams and characterisation tests.

## Where the legacy code is
1. `legacy/` in this repo (read-only; `guard-paths` blocks writes to the paths in `.claude/ai-kit.json` `read_only`), or
2. a sibling repo listed in `docs/architecture/system-map.md`, read with `kit-sibling tree|read <repo> <path>`, or
3. neither: say "The legacy code isn't available here; I can work from docs/legacy/ only." and stop guessing.

## Steps
1. Find the area's entry points in `docs/legacy/areas.md` (create it on first use: area → entry files → also read). For C++ start at the process entry (`main`, service loop, message dispatcher), the headers that define the records (`struct`s, `#pragma pack`), and the SQL (embedded SQL `EXEC SQL`, CLI/ODBC calls, stored procedure calls).
2. Delegate the deep read to the **`legacy-archaeologist`** agent with a focused question list: rules and validations, magic numbers and codes, error paths and return codes, side effects (files, queues, DB2 writes, other processes), transactions and commit points, and date/time and codepage handling.
3. Verify every claim against the source yourself or through the agent's `path:line` citations.
4. Update docs, keeping existing IDs (never renumber):
   - `business-rules.md`: `BR-###` rows with evidence and a decision: **Keep**, **Change** (say how), **Drop** (say why), or **Decision needed** (name the spec).
   - `known-defects.md`: `SEC-##` (with an exploit sketch and the must-not-regress control) or `DEF-##`.
   - `parity-matrix.md`: the feature, its legacy location, the target repo, and the status.
   - `docs/data/db2/`: for each DB2 table the area touches, the DDL **if the user provides it** (agents never connect to DB2), plus which legacy programs read or write it.
5. Summarise: rules found, decisions needed, security issues (most severe first), and DB2 tables shared with the modern apps.

## Rules
- Distinguish **intent** (comments, docs, UI text) from **behaviour** (what the code does, including undefined behaviour and overflow). Record behaviour and flag the gap.
- Never copy secrets, connection strings, hostnames or personal data from the legacy sources or their config files.
- When a rule depends on data ("are all order numbers 10 digits?"), write the read-only query that would answer it and ask the user or DBA to run it; never guess.
