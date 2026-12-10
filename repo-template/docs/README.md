# Docs map

What lives where. Agents read narrowly: the row that matches the task, not the whole folder.

| Path | Holds | Changed by |
|---|---|---|
| `roadmap.md` | Current phase and the ordered, ticked work items | each slice or card that finishes an item |
| `specs/` | Feature specs (`NNN-slug/spec.md`) for tier-L cards; index in `specs/README.md` | `/ai-kit:write-spec`; only a person sets Approved |
| `work/` | Briefs for tier-M cards, when the brief record is `file` | `/ai-kit:implement-card` |
| `adr/` | Architecture decisions; index in `adr/README.md` | `/ai-kit:record-adr` |
| `architecture/system-map.md` | Every sibling repo, its host and its contracts (same file in every repo) | copied from the team's master |
| `architecture/stack-map.md` | Which skill and rule apply to which path | when a stack area is added |
| `architecture/event-catalog.md` | Kafka topics: owner, key, schema, compatibility, consumers | the owning repo, with each topic change |
| `architecture/domain-model.md` | Aggregates, invariants, ubiquitous language links | domain changes |
| `architecture/conventions.md` | Naming, layout and coding conventions not covered by the kit | rarely |
| `data/db2/` | DB2 DDL the user provided (`<SCHEMA>.<TABLE>.sql`), never data | saved with the user's OK |
| `contracts/` | OpenAPI snapshot and message schemas, if not kept in code | each contract change |
| `legacy/` | What the C++ system does: areas, business rules, defects, parity | `/ai-kit:legacy-analysis` |
| `design/` | UX patterns and the accessibility standard | UI specs |
| `product/` | Vision and glossary | the product owner |
| `ops/journal.md` | Platform changes that ran (written by the `guard_platform` hook) | the hook; people add context |
| `runbooks/` | Incident, rollback, restore and setup runbooks | after each incident or new procedure |
