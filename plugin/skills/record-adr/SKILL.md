---
name: record-adr
description: Record an architecture decision as a numbered ADR in docs/adr/ using the template, including the supersede flow and the index update. Use when a technical or design decision with lasting consequences is made or changed (a library, pattern, contract or versioning policy, data store, hosting, security model), or when the user says "record a decision" or /record-adr.
argument-hint: "<decision title>"
---
# Record an ADR

1. Find the next number: the highest `docs/adr/NNNN-*.md` + 1, zero-padded to 4 digits.
2. Copy `docs/adr/0000-template.md` to `docs/adr/NNNN-kebab-title.md`. Fill **Context** (forces, evidence with citations), **Decision** (active voice, concrete rules), **Consequences** (positive, negative, follow-ups with spec or card IDs), **Alternatives considered** (table).
3. Status: `Proposed` unless the user has already agreed, in which case `Accepted`. Date = today (absolute, YYYY-MM-DD).
4. **Superseding:** set the old ADR's status to `Superseded by ADR NNNN` and link both ways. Never delete or rewrite an accepted ADR beyond its status line.
5. Update the table in `docs/adr/README.md`. If the decision changes rules the agents must follow, update the repo's `CLAUDE.md` / `AGENTS.md` (or say which kit rule or skill should change) in the same change.
6. A decision that affects sibling repos (a shared contract, a package policy) belongs in every affected repo: record it here and list the siblings that need the same ADR or a link to it.
7. Optional: ask the **`architect`** agent to check the ADR against existing ADRs and conventions.

Keep ADRs short (one page at most). One decision per ADR.
