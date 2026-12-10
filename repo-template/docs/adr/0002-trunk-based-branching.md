# ADR 0002: Trunk-based branching

- **Status:** Proposed
- **Date:** YYYY-MM-DD
- **Deciders:** <team>
- **Related:** ADR 0004; `azure-pipelines/ci.yml`, `deploy.yml`

## Context
Long-lived branches drift from `main`, hide integration problems and make agent work hard to review. Agents produce many small changes; they need one predictable path to production.

## Decision
We will:
- Keep `main` always releasable. Work happens on short-lived branches named `feat/…`, `fix/…`, `docs/…` or `chore/…`, one card or slice each, merged within days.
- Merge by **squash** through a pull request only; no direct pushes to `main`, no force pushes. Branch policies (Azure Repos) or rulesets (GitHub) require the CI pipeline and resolved threads.
- Keep a branch current by **merging `main` into it**, not rebasing a branch others may have pulled.
- Ship unfinished features behind a toggle, not on a branch.
- Build once from `main`; promote the same artifact or image digest through environments, with an approval on production (`deploy.yml`).
- Tag releases `vMAJOR.MINOR.PATCH` from `main`; package repos publish from those tags.

## Consequences
- Positive: small reviews, early integration, one deploy path.
- Negative / costs: toggles to manage; discipline to keep branches short.
- Follow-ups: branch policy or ruleset set up per repo (`docs/runbooks/`).

## Alternatives considered
| Option | Why not |
|---|---|
| GitFlow (develop, release branches) | Long-lived branches; merges late; more ceremony than the team needs |
| Environment branches | Different code per environment; promotes source instead of artifacts |
