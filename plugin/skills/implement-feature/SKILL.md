---
name: implement-feature
description: Implement an Approved spec (or an agreed card brief handed over by implement-card) as a vertical slice on a branch, with AC-traced tests, build, test and run verification, triggered reviews (code-reviewer always; security-auditor, db-specialist, platform-reviewer, ux-a11y-reviewer on triggers), then status and CHANGELOG updates, a PR, and a merge when every gate is green. Use when the user asks to build or implement a spec, feature, AC or "the next slice". For a pasted card or a work-item id, start with implement-card instead.
argument-hint: "<NNN-slug [slice] | next>"
---
# Implement a feature slice

`next` = the first unticked item in `docs/roadmap.md`.

## 1. Gate
- **Spec work:** the spec's status is `Approved` or `In progress`. Anything else → stop and say what's missing. Open questions without an answer take their **recommended default**; say which ones you assumed.
- **Card work** (from `implement-card`): the human said "go" on the brief (tier M) or the tier is S.
- The working tree is clean and the main branch is up to date. Branch `feat/<spec-id>-<slug>` or `feat/<card-id>-<slug>`.

## 2. Plan
Map each AC in this slice to the layer and test that proves it. Read `docs/architecture/stack-map.md` and load only the skills and rules that match the files you'll touch. Use the **`architect`** agent only for a new project, package, pattern or cross-cutting concern. A change that spans repos: do only this repo's part, in the dependency order the spec or brief gives.

## 3. Build (vertical slice, by repo kind)
- **api / lambda:** domain → application (command or query + handler + validator, `Result<T>`) → infrastructure (DB2 queries against the saved DDL, DynamoDB, Kafka producers and consumers) → API endpoint or Lambda handler → security must-not-regress tests. See `templates/dotnet-slice.md`.
- **angular-app:** API client or service → NgRx (actions, `createFeature` reducer, selectors, effects) when the state is shared, signals when it is local → typed reactive form → smart and presentational components → states (empty, loading, error, success, no permission). See `templates/angular-slice.md`.
- **nuget-lib / npm-lib:** public API first (tracked), then the implementation, tests, CHANGELOG and version bump (`shared-packages`).
- **infra:** Terraform or manifests, `fmt` and `validate` clean, a plan output for the PR (`terraform`, `openshift-hosting`).
Write the test for each AC as you go and tag it (`[Trait("AC","…")]` or `it('<AC> …')`).

## 4. Verify
Build with warnings as errors; format and lint clean; `kit-test` for the touched suites (runs in the background, reports FAIL or HANG quickly); run the app or the function and exercise the change (or say why you couldn't); `kit-check-slice <spec-or-card> <ACs>`. The full list is `references/slice-checklist.md`.

## 5. Review (one parallel pass on the diff)
| Agent | When |
|---|---|
| `code-reviewer` | always |
| `security-auditor` | endpoints, handlers, input, auth, PII, SQL, uploads, headers, secrets, scripts |
| `db-specialist` | DB2 query code, a new DynamoDB table, key or GSI, a bulk update, a slow query |
| `platform-reviewer` | Terraform, OpenShift manifests, pipelines, Lambda IAM or event sources |
| `ux-a11y-reviewer` | a new component, page pattern or form; UI copy-only changes skip it |
Give each reviewer the spec or brief, the AC text, the diff and the verify results; ask for at most 8 high or medium findings. Fix high and medium findings; list the rest in the PR.

## 6. Close
Update the spec status (or the brief record, see `implement-card`), `CHANGELOG.md` and the roadmap line. Commit `feat(<area>): <summary>` with the card link. Open the PR from the repo's template with a `## Reviews (<head sha 12>)` section, one `- <reviewer>: <result>` line each. Run `git push`, `gh pr create` / `az repos pr create` and the merge **as commands on their own**: `guard-git` checks them.

## 7. Merge
Only when CI is green, the PR is not a draft, threads are resolved and the Reviews section matches the head commit. Otherwise leave it for the user and say what's blocking.
