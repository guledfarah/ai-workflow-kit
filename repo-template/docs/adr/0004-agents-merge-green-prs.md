# ADR 0004: Agents may merge green PRs

- **Status:** Proposed
- **Date:** YYYY-MM-DD
- **Deciders:** <team>
- **Related:** ADR 0001, ADR 0002; ai-kit hook `guard_git`; `.claude/ai-kit.json`

## Context
Waiting for a person to press "merge" on a PR whose checks, reviews and threads are all green adds delay without adding judgement. Some changes do need a person: pipelines, infrastructure, agent configuration, package manifests, ADRs and spec approvals.

## Decision
We will let an agent merge a pull request **only** when the `guard_git` hook finds all of these true; otherwise it asks the user:
- the PR is open, not a draft, targets `main`, and its branch is up to date with `main`;
- the required checks (`checks` in `.claude/ai-kit.json`) are green on the head commit, and the branch policies pass (Azure Repos);
- every review thread is resolved;
- the description has a `## Reviews (<head sha 12>)` section with a line for each triggered reviewer, for the commit being merged;
- no protected file changed: pipelines, `infra/`, `deploy/`, `.claude/`, `.github/`, `.azuredevops/`, `CLAUDE.md`, `AGENTS.md`, `.mcp.json`, package manifests and lock files, `docs/ops/`, `docs/adr/`, plus the repo's `protected` list; and no spec status was set to Approved.

The merge is a squash merge run as a command on its own (`gh pr merge N --squash --match-head-commit <sha>` or `az repos pr update --id N --status completed --squash true`). Agents never merge through the REST API, never bypass policies, and never force-push.

## Consequences
- Positive: routine changes flow without waiting; people review what matters.
- Negative / costs: the guard must be kept in step with branch policies; protected paths are a judgement call per repo.
- Follow-ups: set `checks` and `protected` in `.claude/ai-kit.json` for each repo.

## Alternatives considered
| Option | Why not |
|---|---|
| A person merges every PR | Delay without added judgement on green, low-risk changes |
| Auto-complete on every PR | No check on protected files, review evidence or spec approvals |
