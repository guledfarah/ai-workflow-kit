# Spec NNN: <Feature name>

- **Status:** Draft <!-- Draft → In review → Approved (user only) → In progress → Done | Superseded -->
- **Owner:** <author> · <approver>
- **Card:** <AB#1234 | #12 | none>
- **Repos:** <this repo; siblings with their part, in dependency order (package → API → app)>
- **Phase:** <roadmap phase>
- **Related:** BR-…, SEC-…, ADR …, specs …
- **Last updated:** YYYY-MM-DD
<!-- Cap: 25 ACs and about 4,000 words. Legacy-parity rules and security, privacy and accessibility ACs are never cut; new extras go to "Later". -->

## 1. Problem and goals
Why this exists; who benefits; how success is measured.

### Non-goals
-

## 2. User stories
- As a <role>, I want <capability> so that <outcome>.

## 3. Business rules
| BR | Rule (short) | Decision for this spec |
|---|---|---|

## 4. Acceptance criteria
<!-- Given/When/Then, one behaviour each. AC-NNN-90..99 are reserved for security must-not-regress criteria. -->
**AC-NNN-01: <title>**
Given …
When …
Then …

### Security must-not-regress
**AC-NNN-90 (SEC-xx): <title>**
Given … When … Then …

## 5. Authorization matrix
| Action | Anonymous | Authenticated user | Owner of the record | <Role> | Admin |
|---|---|---|---|---|---|

## 6. Data and contract impact
- **DB2** (shared with the legacy apps; no DDL from this team): tables read · tables written · DDL on file in `docs/data/db2/` (or "asked for") · locking and isolation notes · **DBA requests** (none, or the exact change for the DBA).
- **DynamoDB:** tables and indexes · access patterns (key condition per pattern) · TTL · capacity mode.
- **Kafka:** topics produced and consumed · schema changes and compatibility mode · catalog entry in `docs/architecture/event-catalog.md`.
- **API contract:** endpoints added or changed in the OpenAPI document; breaking? (versioning plan) · consumers from `system-map.md`.
- **Shared packages:** package changes needed (a task for the package repo) · version bumps.
- **PII touched** (classification) · retention · what is logged (no PII).
- **Observability:** new log events or fields · spans or RUM custom events · a Splunk search, dashboard or alert to ask for (people create them, agents don't).
- **Infra:** Terraform modules, OpenShift objects, Lambda functions and IAM changes.

## 7. UX & accessibility
<!-- Template: the ai-kit plugin's ux-design skill (templates/ux-section.md). Point to docs/design/ux-patterns.md and the approved mock-ups; add a wireframe only for a screen neither covers. -->
### Flow
### Screens and states
### Wireframes (only where needed; 360 / 768 / 1280)
### Microcopy (i18n keys)
### Accessibility notes
### UX acceptance criteria

## 8. Test plan
| AC | Level (unit / integration / contract / component / e2e / golden-master) | Notes |
|---|---|---|

## 9. Rollout
Feature toggles, deploy order across repos, data backfills (by the DBA for DB2), release notes, rollback.

### Slices
| Slice | ACs | Repo | Depends on | Review triggers |
|---|---|---|---|---|

## 10. Open questions
<!-- Every question has a recommended default; a slice takes it and lists it under "Decisions for you" unless it is about security, privacy or data loss. -->
| # | Question | Owner | Recommended default | Answer |
|---|---|---|---|---|

## 11. Later
Extras left out of this spec to stay within the cap.
