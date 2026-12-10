---
paths:
  - "docs/**/*.md"
  - "CHANGELOG.md"
---
# Documentation rules
- **IDs are permanent:** `BR-###` (business rule), `KD-###` (known legacy defect), `AC-<spec>-##` or `<card>-##` (acceptance criteria), ADR `NNNN`, spec `NNN-slug`. Never renumber; retire with a status.
- Specs follow `docs/specs/_template.md`. Statuses: `Draft → In review → Approved → In progress → Done` (or `Superseded`). **Only the user sets Approved.**
- ADRs follow `docs/adr/0000-template.md`. Statuses: `Proposed → Accepted → Superseded by NNNN / Deprecated`. Never delete; supersede.
- Legacy citations: `path:line` relative to the legacy root or sibling repo; verify line numbers when the source is available.
- `docs/data/db2/` holds table DDL the user supplied: structure only, never rows, credentials or hostnames.
- Links are relative and must resolve. Diagrams in Mermaid. Plain, concise English.
- Never put secrets, connection strings, account IDs, hostnames of private systems or personal data in docs.
- Keep `docs/roadmap.md`, spec statuses and `system-map.md` current in the same PR as the change.
