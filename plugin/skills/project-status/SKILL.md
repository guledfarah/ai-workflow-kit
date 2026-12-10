---
name: project-status
description: Report where this repo stands and recommend the single next step. Read-only. Reads the roadmap phase, spec statuses, Proposed ADRs, open decisions, the parity matrix, git state, open PRs and CI on GitHub or Azure DevOps, and the cards assigned to the current sprint when Boards is used. Use when the user asks "where are we", "what's next", "status", at the start of a work session, or before planning.
---
# Project status (read-only)

Gather, skipping anything the repo doesn't have:
1. `docs/roadmap.md`: the `**Current phase:**` line and the first unticked item.
2. `docs/specs/README.md`: specs by status; any spec `In progress` and its open slices.
3. `docs/adr/README.md`: ADRs still `Proposed`.
4. `docs/legacy/parity-matrix.md`: counts by status, when present.
5. Open decisions: open questions in `In progress` specs and briefs in `docs/work/`.
6. Git: branch, uncommitted files, ahead/behind the main branch (`git status -sb`, `git log --oneline -5`).
7. PRs and CI, by host (from the `origin` URL):
   - GitHub: `gh pr list --author @me --json number,title,isDraft,reviewDecision,statusCheckRollup`, `gh run list --limit 5`.
   - Azure DevOps: `az repos pr list --creator <me> --status active --output table`, `az pipelines runs list --top 5 --output table`.
8. Cards (only if the repo uses them): AzDO `az boards query --wiql "SELECT [System.Id],[System.Title],[System.State] FROM WorkItems WHERE [System.AssignedTo] = @Me AND [System.IterationPath] = @CurrentIteration"`, or GitHub `gh issue list --assignee @me`.
9. Optional, if the user asks for runtime health: the read-only checks in `operations` (pods, rollout status, recent Lambda errors).

## Report (25 lines at most)
- **Phase** and the next roadmap item.
- **In flight:** branch, PRs (state, checks, review), specs or cards in progress.
- **Waiting on the user:** specs to approve, Proposed ADRs, briefs waiting for "go", open questions, PRs the user merges.
- **Risks:** red CI, stale branches, a sibling contract change pending.
- **Next step:** one concrete recommendation with the skill to run (`/ai-kit:implement-card AB#123`, `/ai-kit:implement-feature next`, …).

Never change anything from this skill: no commits, no card updates, no pipeline runs.
