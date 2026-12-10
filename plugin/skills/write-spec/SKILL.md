---
name: write-spec
description: Write or revise a feature spec in docs/specs/ from the template, covering user stories, business-rule references, Given/When/Then acceptance criteria, an authorization matrix, data and contract impact (API, Kafka, DB2, DynamoDB), a UX and accessibility section for UI work, a test plan, must-not-regress security criteria and open questions. Runs the spec-reviewer (and ux-a11y-reviewer for UI) agents. Use when the user asks for a spec, a feature design or acceptance criteria, when implement-card triages a card as L, or before any large implementation.
argument-hint: "<NNN-slug | card id | feature description>"
---
# Write a spec

Specs are the contract between the user and the agent for large or risky work (tier L in `implement-card`). **Only a human moves a spec to Approved**; `implement-feature` refuses anything else.

## Steps
1. **Context:** read `docs/roadmap.md`, related specs, the relevant ADRs, `docs/architecture/system-map.md` (who else uses the contracts you'll touch) and, when the work replaces legacy behaviour, `docs/legacy/business-rules.md` and `known-defects.md` for the area. If the legacy rules are thin, run `legacy-analysis <area>` first. For UI, read `docs/design/ux-patterns.md`.
2. **Create or locate** `docs/specs/NNN-slug/spec.md` from `docs/specs/_template.md` (next number from `docs/specs/README.md`). Status `Draft`. If the spec comes from a card, put the card link at the top.
3. **Fill the sections** (see `references/writing-acs.md`):
   - Problem, goals, non-goals; who is affected.
   - User stories → **AC-NNN-##** in Given/When/Then; each AC testable, one behaviour, observable outcome.
   - Business rules: cite `BR-###` and state Keep / Change / Drop for this spec.
   - **Authorization matrix:** every action × role (the roles in `docs/product/glossary.md`).
   - **Contracts:** API endpoints (request, response, errors as ProblemDetails, version), Kafka topics and event versions, shared package API changes, and for each one the consumers listed in `system-map.md`. A breaking change needs a migration path.
   - **Data:** DynamoDB tables, keys and GSIs; DB2 tables read or written, **from the DDL in `docs/data/db2/`** (ask the user for any that's missing; never guess columns). A DB2 schema change is not designed here: list it as a request for the DBA and an open question. PII classification.
   - **Infrastructure:** Terraform, OpenShift, pipeline and Lambda changes, if any.
   - **UX & accessibility** (UI work only): write it with the `ux-design` skill. Point to `docs/design/ux-patterns.md` and approved mock-ups instead of redrawing a pattern. List flows, every state per screen, microcopy, and accessibility notes that differ from the pattern.
   - **Must-not-regress security ACs** (`AC-NNN-90..99`) for every security risk the spec touches.
   - Test plan: which ACs at which level (unit, integration, contract, component, E2E).
   - Open questions, each with an owner and a **recommended default**.
   - Slices of about 1.5 hours each, with their ACs, in build order. A change that spans repos lists the slices per repo in dependency order (shared package → API → app).
4. **Keep it inside the cap: 25 ACs and about 4,000 words.** Move extras to the template's "Later" section. **Never cut** a legacy-parity rule or a security, privacy or accessibility AC; if those alone pass 25, keep them and say so.
5. **Review, one round:** run **`spec-reviewer`** (and **`ux-a11y-reviewer`** when there is UI) in parallel; fix their findings or record them as open questions. Set status `In review`.
6. Update `docs/specs/README.md` (and the parity matrix when there is one). Ask the user to review, listing the open questions that need their answer. If the work has a card, offer to post the spec link on it (`work-items`).

## Quality bar
- No AC uses vague words ("fast", "user-friendly", "properly"); quantify or describe the observable outcome.
- Every BR cited for the area is covered by an AC or explicitly out of scope.
- Every contract change names its consumers and says whether it is breaking.
- Every state (empty, loading, error, success, no permission) appears in the UX section for each screen.
