---
name: cpp-migration
description: Migrate behaviour from the legacy C++ system to .NET APIs and Angular apps with the strangler-fig pattern. Covers inventory and slicing, choosing seams, characterisation (golden-master) tests that pin legacy behaviour, interop options (service boundary, Kafka, shared DB2 tables, P/Invoke or C++/CLI as a last resort), mapping C++ data shapes (packed structs, fixed-width CHAR, endianness, EBCDIC/CCSID, implicit decimals), coexistence on shared DB2 tables, cut-over per slice with a toggle, and the parity matrix. Use when planning or implementing any piece of the C++ to .NET + Angular migration. Pairs with legacy-analysis.
---
# C++ → .NET + Angular migration

The legacy C++ code is **read-only**: it's where business rules come from, never patterns. Rules are cited as `BR-###` from `docs/legacy/business-rules.md`; defects in `docs/legacy/known-defects.md` are not ported.

## 1. Inventory and slicing
- `legacy-analysis` maps an area first: entry points, programs/modules, the DB2 tables each reads and writes, files and queues, screens or reports, batch schedules.
- Slice by **business capability** (e.g. "change delivery address"), not by C++ module. A slice is small enough to cut over on its own and has a clear owner of each table it writes.
- Record each slice in `docs/legacy/parity-matrix.md`: capability · legacy entry point (file:line) · new home (repo, endpoint/screen) · rules (BR IDs) · status (Not started / Shadow / Cut over / Retired) · toggle.

## 2. Choose the seam
| Seam | When | Notes |
|---|---|---|
| **UI/route seam** | The C++ system has a UI or is called by a front end | New Angular screen calls the new API; old screen retired per slice |
| **API seam** | Callers already go through a service/gateway | Route the capability to the new .NET API behind the gateway; toggle per route |
| **Event seam** | The capability reacts to or emits events | New service consumes/produces Kafka topics; the C++ side keeps working until retired |
| **Shared DB2 tables** | Both systems must read/write the same data during coexistence | Only with the locking, isolation and optimistic rules in `db2-data-access`; one writer per column set where possible |
| **In-process interop** (P/Invoke, C++/CLI) | A pure calculation library is too risky to rewrite now | Last resort: Windows-only for C++/CLI, blocks Linux containers on OpenShift; wrap behind an interface so it can be replaced; record an ADR |

Prefer seams that let both systems run side by side and be compared.

## 3. Pin the behaviour (characterisation tests)
- Before rewriting a rule, capture **golden-master cases**: inputs and the legacy outputs (from the C++ test suite, logs, reports, or cases the user or QA supplies; agents never run the legacy system against production data).
- Store them as data under `tests/golden/<capability>/` (no personal data; synthetic or masked values).
- The .NET implementation must reproduce them, except where a known defect is deliberately fixed: those cases are marked `defect: KD-###` with the new expected value.
- Edge cases C++ often hides: integer overflow and truncation, implicit `CHAR` padding, rounding mode (banker's vs half-up), date boundaries and time zones, uninitialised fields, locale-dependent formatting.

## 4. Map the data shapes
| Legacy | Modern |
|---|---|
| Packed struct / fixed-width record | An explicit parser with a field table (offset, length, type), tested with golden bytes; no `StructLayout` copying in business code |
| `char[n]` fixed width | `string` trimmed at the edge; width validated on write |
| Implied decimal (`9(7)V99`, cents in `long`) | `decimal` with explicit scale |
| Endianness / `#pragma pack` | Explicit `BinaryPrimitives` reads |
| EBCDIC / CCSID | `Encoding.GetEncoding(<ccsid>)` with `System.Text.Encoding.CodePages`, decided once at the boundary |
| Status chars (`'A'`, `'C'`) | Enums mapped in Infrastructure (`domain-modeling`) |
| Error codes / `errno` | `Result` kinds and ProblemDetails |
| Global state, singletons | Explicit dependencies |

## 5. Coexist, compare, cut over
1. **Shadow:** the new path runs alongside (reads, or writes to a side table/topic) and results are compared and logged as counts, never with PII.
2. **Cut over** per slice behind a toggle (feature flag or gateway route), in a release the user approves; rollback = flip the toggle.
3. **Retire:** remove the legacy path's callers, mark the parity row Retired, and note any DB2 columns the C++ code no longer writes (the DBA decides on schema changes).

## 6. Rules
- No line-by-line translation. Re-express the rule in the domain model with tests.
- Every slice has: BR citations, golden-master tests, a parity-matrix row, a rollback path.
- A change to a shared DB2 table's schema stops for the DBA (`db2-data-access`).
- A new interop dependency (C++/CLI, native libraries in containers) needs an ADR (`record-adr`) and the `architect` agent.
