# Specs

Specs are for tier-L work (see `/ai-kit:implement-card`): vague or missing ACs, a new contract, topic or table, infra, auth or PII, or a change across several repos. Smaller cards use a brief instead.

Write specs with `/ai-kit:write-spec`. Each lives in `docs/specs/NNN-slug/spec.md` (copy [_template.md](_template.md)). **Only a human approves** (sets `Status: Approved`); `implement-feature` refuses anything that isn't Approved.

| Spec | Title | Card | Phase | Status |
|---|---|---|---|---|

AC IDs: `AC-<spec>-<nn>`; `90–99` are reserved for security must-not-regress criteria. Card ACs in briefs use `<card>-<nn>` (for example `AB1234-01`).
