---
name: init-repo
description: Scaffold the AI workflow into the current repository from the kit's repo-template - a thin CLAUDE.md and AGENTS.md, .claude/settings.json and ai-kit.json, the docs/ skeleton (specs, ADRs, system and stack maps, data/db2, ops journal, roadmap), azure-pipelines starters, PR and issue templates and .mcp.json with servers off. Shows the file list, asks, never overwrites an existing file, then asks for the values to fill in (repo kind, mission, versions, commands, brief record). Use once per repo, or when the user runs /ai-kit:init-repo.
argument-hint: "[api | angular-app | nuget-lib | npm-lib | lambda | infra]"
disable-model-invocation: true
---
# Initialise a repo

The template is the kit clone's `repo-template/` folder. Find it in this order:
1. `~/.claude/ai-kit-home/repo-template/` (`install.py` links `~/.claude/ai-kit-home` to the kit clone);
2. `${CLAUDE_PLUGIN_ROOT}/../repo-template/` (only when the plugin runs straight from the clone; installed plugins are copied to a cache without it);
3. otherwise ask the user for the kit clone's path.

## 1. Check
- Run from the repo root (`git rev-parse --show-toplevel`); the working tree is clean.
- Repo kind: the argument, or ask: `api | angular-app | nuget-lib | npm-lib | lambda | infra`.
- Host: `origin` URL → `github` or `azdo`.

## 2. Show the plan and ask
List every template file with one of: **new**, **exists, skipped**, or **not for this kind** (e.g. `azure-pipelines/templates/nuget-pack.yml` only for `nuget-lib`; `deploy/` notes not for libraries; `.github/` templates only for GitHub repos, `.azuredevops/` only for Azure Repos). Ask once: copy the **new** files?

**Never overwrite** an existing file. For an existing `CLAUDE.md` or `AGENTS.md`, offer instead to append the template's sections that are missing, shown as a diff first.

**Rules fallback.** If the user says path-scoped rules from `~/.claude/rules/ai-kit/` don't load (README post-install check 1), also offer to copy the rules the repo kind needs from `~/.claude/ai-kit-home/user/claude/rules/` into the repo's `.claude/rules/`. They're copies, so say they must be re-copied when the kit updates.

## 3. Copy
Copy the approved files with the Write tool (so the repo's hooks run on them). Replace `MyApp` only where the user gave a name.

## 4. Fill in (ask in one message, with defaults)
1. Repo kind and one-line mission (CLAUDE.md §1).
2. Stack versions if they differ from the defaults (.NET 10, Angular 22, Node LTS) (§3).
3. Build, test, lint and run commands (§6); the default branch and git host (§7).
4. **Brief record:** `commit` (default) | `pr` | `file` | `work-item` (§7).
5. Rows for `docs/architecture/system-map.md`: this repo and the siblings it talks to (copy the team's map if one exists in another repo: `kit-sibling read <repo> docs/architecture/system-map.md`).
6. `.claude/ai-kit.json`: `main`, the `checks` names the merge guard requires, `read_only` paths (e.g. `legacy/`).

## 5. Finish
Show `git status`, and suggest one commit `chore: add AI workflow scaffolding` for the user to make (don't commit unless asked). Remind them to run the README's post-install checks once.
