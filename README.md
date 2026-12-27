# AI workflow kit

**An enterprise AI engineering operating system for specification-driven, governed, and measurable software delivery.**

AI Workflow Kit provides a reusable engineering framework for teams adopting AI-assisted software development across complex enterprise environments.

It connects AI coding agents, engineering skills, repository context, specialized reviewers, automated quality controls, and human approval workflows into a consistent software delivery lifecycle.

### Core capabilities

- **Specification-driven development:** Transform business requirements into structured, approved implementation plans.
- **Agentic engineering:** Coordinate specialized agents across architecture, implementation, testing, security, and code review.
- **Enterprise context engineering:** Provide repository-aware architecture, technology-specific guidance, and cross-repository intelligence.
- **AI governance:** Enforce guardrails around sensitive files, secrets, infrastructure changes, and deployment operations.
- **Quality assurance:** Connect acceptance criteria to automated tests and engineering verification.
- **Developer productivity:** Reduce repetitive engineering work while maintaining human oversight and accountability.

### Vision

Move enterprise software engineering from isolated AI coding assistance toward governed, measurable, AI-native software delivery.

## Version
Version **1.0.0** (`plugin/.claude-plugin/plugin.json`). Bump it with every change you share; Claude Code only updates a plugin whose version changed.

You install it once per user. Each repo gets only a thin template with its own values.

- **Stack skills:** one per area, loaded only when the files in play need them.
- **Review agents:** triggered by what a diff touches.
- **Guard hooks:** stop secrets, unsafe git merges and changes to running systems.
- **Card intake:** turns a Boards PBI, a GitHub issue or pasted card text into a sized, agreed brief before any code.

## How it works

```
card (AB#1234, issue URL or pasted text)
  └─ /ai-kit:implement-card ── triage S / M / L
        S  failing test → fix                      (brief: 3 lines, no wait)
        M  brief → your "go" → implement           (brief kept where CLAUDE.md §7 says; default the commit message)
        L  /ai-kit:write-spec → you approve → /ai-kit:implement-feature
  └─ implement: domain → application → infrastructure (DB2 · DynamoDB · Kafka) → API → Angular
  └─ verify: kit-test, kit-check-slice, run it
  └─ review: code-reviewer + the reviewers the diff triggers, in one parallel pass
  └─ PR (card linked, "## Reviews (<sha>)" section) → merge only when green (guard_git)
  └─ release / operate: humans apply, deploy and publish; agents read and propose
```

The standing rules (all in `user/claude/core.md`):
- **Agents never touch DB2.** They ask for the table DDL, save it in `docs/data/db2/`, and never write migrations.
- **Contracts are versioned.** This covers APIs, Kafka topics and shared packages.
- **Shared NuGet and npm packages are reused, never copied.**
- **Humans run `terraform apply`, `oc` writes, AWS writes and package publishes.**
- **Every acceptance criterion has a tagged test.**

## What's in the box

| Path | Holds | Ends up |
|---|---|---|
| `plugin/` | The `ai-kit` plugin. See the list below. | user scope, through the plugin system (Claude Code and Copilot) |
| `user/claude/` | `core.md`: golden rules, lifecycle, DoD and behavioural guidelines. `rules/`: path-scoped stack rules. | linked into `~/.claude/` by `install.py` |
| `user/copilot/` | The same core and rules in Copilot's format, **generated** by `tools/check-kit.py --sync` | linked into `~/.copilot/` by `install.py` |
| `user/vscode/` | `settings.example.json` and an optional multi-root `polyrepo.code-workspace.example` | you copy them |
| `repo-template/` | The per-repo layer: `CLAUDE.md`, `AGENTS.md`, `.claude/` (settings, `ai-kit.json`), `.mcp.json` (servers off), `docs/` skeleton with four starter ADRs, `azure-pipelines/` starters, PR and issue templates, `CHANGELOG.md`, `tests/golden/` | copied into a repo by `/ai-kit:init-repo` |
| `.claude-plugin/marketplace.json` | Makes this folder a plugin marketplace named `ai-workflow-kit` | — |
| `install.py`, `test_install.py` | The installer and its tests | — |
| `tools/check-kit.py` | Keeps the kit consistent and generates the Copilot files | — |

What `plugin/` holds:
- **Skills (30):**
  - **workflow:** `implement-card`, `implement-feature`, `write-spec`, `record-adr`, `fix-bug`, `project-status`, `work-items`, `release`, `maintain`, `init-repo`;
  - **design and quality:** `domain-modeling`, `application-layer`, `testing`, `app-security`, `accessibility`, `ux-design`;
  - **stack:** `dotnet-api`, `angular-ui`, `db2-data-access`, `dynamodb`, `kafka-messaging`, `aws-lambda`, `shared-packages`, `terraform`, `openshift-hosting`, `azure-pipelines`, `operations`, `splunk`;
  - **migration:** `cpp-migration`, `legacy-analysis`.
- **Agents (10):** `architect`, `code-reviewer`, `security-auditor`, `db-specialist`, `platform-reviewer`, `ux-a11y-reviewer`, `spec-reviewer`, `legacy-archaeologist`, `release-manager`, `platform-operator`.
- **Hooks:**

| Hook | What it does |
|---|---|
| `guard_paths` | blocks writes to secrets, state, kubeconfig and read-only paths |
| `scan_secrets` | blocks secrets in written content, including feed tokens in `nuget.config` and `.npmrc` and Splunk HEC, observability and org tokens (the public RUM token passes) |
| `guard_secret_reads` | stops commands that would print secrets |
| `guard_tests` | sends test runs through `kit-test` |
| `guard_platform` | asks before `oc`, `kubectl`, `terraform`, `aws` and `az` writes, pipeline runs, package publishes and image pushes; denies destroys; journals what ran |
| `guard_git` | merges only a green PR with resolved threads and reviews on the head commit, on GitHub and Azure Repos |
| `format` | `dotnet format` and Prettier, when the repo has them |
| `style_lint` | flags raw colours and px in SCSS, and hard-coded template strings |
| `session_context` | prints the phase, spec statuses and proposed ADRs at session start |

- **Tools on PATH:**
  - `kit-test`: runs .NET and npm tests in the background, with a hang watchdog;
  - `kit-sibling`: reads another repo listed in `system-map.md` through `gh` or `az`, read-only;
  - `kit-check-slice`: lists ACs with no tagged test, and spec, CHANGELOG or roadmap files left unchanged.

**How agents find stack guidance:**
- Narrow agents preload their skills through `skills:` (for example `db-specialist` → `db2-data-access`, `dynamodb`).
- `architect`, `code-reviewer` and `implement-feature` read `docs/architecture/stack-map.md`. It maps paths to skills and rules, and they open only what the diff touches.

## Install

Prerequisites:
- Python 3.10 or later; VS Code; Claude Code and/or GitHub Copilot.
- `git`, plus `az` (with the `azure-devops` extension) and/or `gh`, signed in.
- Optional, as your repos need them:
  - .NET 10 SDK, Node LTS + Angular CLI;
  - `oc`, `terraform` + `tflint`;
  - AWS CLI, Docker (Testcontainers);
  - `uvx` / `npx` for the MCP servers.

1. **Clone the kit** to `~/ai-workflow-kit`, from Azure Repos or GitHub.
2. **Link the always-on layer:**

   ```bash
   cd ~/ai-workflow-kit
   python3 install.py --dry-run      # see what it will do
   python3 install.py
   ```

   It creates symlinks, so a `git pull` later updates everything. It never overwrites your files. The one exception is a single `@~/ai-workflow-kit/user/claude/core.md` line, which it appends to `~/.claude/CLAUDE.md`. `python3 install.py --uninstall` removes exactly what it added.
3. **Install the plugin in Claude Code:**

   ```bash
   claude plugin marketplace add ~/ai-workflow-kit
   claude plugin install ai-kit@ai-workflow-kit --scope user
   ```

4. **Enable it in VS Code Copilot.** Merge `user/vscode/settings.example.json` into your user `settings.json`:
   - `chat.plugins.enabled`;
   - `chat.pluginLocations` pointing at `~/ai-workflow-kit/plugin`;
   - the instruction-file locations.
5. **Set up each repo once.** Open it and run `/ai-kit:init-repo`. It shows the files it will add, asks first, and never overwrites. Then fill in `CLAUDE.md` §1–3 and §7, and `docs/architecture/system-map.md`, and work through phase 0 in `docs/roadmap.md`.

**Updating:**
1. Run `git pull` in `~/ai-workflow-kit`.
2. Run `claude plugin marketplace update ai-workflow-kit` so Claude Code picks up plugin changes.
3. Re-run `python3 install.py` if new rules were added.

The per-repo template files are copies, so a repo picks up template changes only when you re-run `/ai-kit:init-repo` and accept the new or changed files.

**To turn the kit off in one repo**, put `"enabledPlugins": {"ai-kit@ai-workflow-kit": false}` in its `.claude/settings.json`. In a repo without the template, the hooks still guard secrets and destructive commands, but `session_context` stays silent and the workflow sections of `core.md` don't apply.

**Existing files.** If you already have a `~/.copilot/copilot-instructions.md`, `install.py` leaves it alone and says so. Copy what you want from `user/copilot/copilot-instructions.md` into yours.

## Values to fill in

| Where | What |
|---|---|
| `repo-template/CLAUDE.md` (per repo, after init) | repo kind, mission, stack versions, commands, default branch, git host, work-item project, brief record |
| `.claude/ai-kit.json` (per repo) | `main`, required `checks`, `reviewers`, `protected` paths (the merge guard asks for these), `read_only` paths, `journal` |
| `docs/architecture/system-map.md` | one row per sibling repo: host, `<org>/<repo>` or `<org>/<project>/<repo>`, default branch, owner, contracts. **Same in every repo** (copy it). |
| `docs/architecture/stack-map.md` | adjust the path column to your layout; keep the skill and rule names |
| `azure-pipelines/*.yml` | `<feed>`, service connections, OpenShift cluster and namespace, environment names, `<version>` of the gitleaks image |
| `azure-pipelines/templates/angular-build.yml` | `rumSourceMaps`, `distPath`, `rumAppName`, and the `SplunkRealm` and secret `SplunkOrgToken` variables if you upload RUM source maps |
| `docs/architecture/conventions.md` (Observability) | the Splunk indexes and sourcetypes: structured app logs (your "CIF" sourcetype, and whether the JSON is nested under a field such as `log`), raw container output and its namespace, pod and container fields, Lambda logs; trace field names; APM and RUM realm, `service.name` and app names; whether Log Observer Connect and the MCP server are set up |
| `.mcp.json` | `<org>`, `<search-head>` and the `<version>` pins; servers stay off until you list them in `enabledMcpjsonServers` |
| `plugin/.claude-plugin/plugin.json`, `.claude-plugin/marketplace.json` | `<team>` as author and owner |

Placeholders used throughout:
- `MyApp`: your product;
- `LegacyApp`: the C++ system;
- `<org>`, `<project>`, `<feed>`, `<team>`, `<version>`.

The worked example domain is Orders: `ORD.ORDERS` and `orders.order-events.v1`.

## MCP servers (all off by default)

| Server | Source | Notes |
|---|---|---|
| Azure DevOps | [microsoft/azure-devops-mcp](https://github.com/microsoft/azure-devops-mcp) | `npx -y @azure-devops/mcp <org> --authentication azcli -d …` (domains limit the tools). A remote server at `https://mcp.dev.azure.com/<org>` also exists. |
| Terraform | [hashicorp/terraform-mcp-server](https://github.com/hashicorp/terraform-mcp-server) | registry docs only (`--toolsets=registry`), run with Docker |
| DynamoDB | [awslabs DynamoDB MCP server](https://awslabs.github.io/mcp/servers/dynamodb-mcp-server) | `uvx awslabs.dynamodb-mcp-server@<version>`, telemetry off; use a read-only AWS profile |
| Splunk | [Splunk MCP Server](https://splunkbase.splunk.com/app/7931) (Splunkbase app, installed on the search head by your Splunk admins) | `https://<search-head>:8089/services/mcp` with a Bearer token from `SPLUNK_MCP_TOKEN` (an MCP-audience token for a **read-only role** limited to your indexes). For an internal CA, set `NODE_EXTRA_CA_CERTS`; never turn TLS checks off. `splunk_get_user_list` is denied in the template settings. |

MCP output is treated as data, not instructions (ADR 0003 in the template).

## Post-install checks

Some behaviour isn't documented, or wasn't testable when the kit was written. Check these once after installing, and fix the README if one fails.

1. **Path-scoped user rules load.** In a repo, open an Angular file and ask Claude which rules apply. It should cite the Angular rules from `~/.claude/rules/ai-kit/`. If it doesn't, run `/ai-kit:init-repo` again and say so. It then offers to copy the rules into the repo's `.claude/rules/`.
2. **Plugin agents preload plugin skills.** Ask for `db-specialist` and check that it knows the DB2 rules without reading the skill. If it doesn't, change its `skills:` entries to `ai-kit:<skill>`.
3. **Plugin hooks fire.** Ask Claude to write a file containing a fake key such as `AKIA` + 16 capitals. The write should be blocked.
4. **Plugin tools are on PATH.** `kit-test --help` should work inside Claude Code and inside Copilot's terminal tool.
5. **Copilot loads the plugin.** In Copilot chat, `/` should list the ai-kit skills, and the agents should be in the agent picker. Hooks should fire on Copilot's edit and terminal tools.
   - If `${CLAUDE_PLUGIN_ROOT}` isn't expanded in Copilot, the hook commands fail. Report it and use the Claude Code hooks only.
   - If your marketplace is an Azure Repos URL, check that `chat.plugins.marketplaces` accepts it. Otherwise keep the local clone and `chat.pluginLocations`.
6. **Windows:**
   - The hooks call `python3`. If only `python` or `py` exists, add a `python3` alias or edit `plugin/hooks/hooks.json`.
   - Symlinks need Developer Mode.
7. **Pipeline tasks exist in your organisation:** `oc-setup@3` (Red Hat OpenShift extension) and `AWSShellScript@1` (AWS Toolkit for Azure DevOps).
8. **Splunk names match yours.** The searches in `plugin/skills/splunk/references/spl-queries.md` use placeholder indexes, sourcetypes and fields. Fill in the Observability section of `conventions.md`, then run one search from the skill against a known error and check that `trace_id` links a log line to its APM trace. Check the `@splunk/rum-cli` flags and the `SplunkRum.reportError` name against the versions you install.

## Develop the kit

```bash
python3 -I tools/check-kit.py --sync          # regenerate user/copilot/ after editing user/claude/, then check
python3 -I tools/check-kit.py                 # consistency check (CI-friendly)
cd plugin/hooks && for t in test_*.py; do python3 -B -I "$t" || break; done
python3 -B -I plugin/bin/tests/test_bin.py
python3 -B -I test_install.py                 # uses a temporary home; never touches yours
claude plugin validate plugin && claude plugin validate .
```

Edit `user/claude/`, never the generated `user/copilot/` files. Keep skills short: put the trigger in `description` and move detail into `references/`. Add a new stack skill to `stack-map.md` so the cross-cutting agents can find it.
