# ADR 0003: Secrets and MCP server policy

- **Status:** Proposed
- **Date:** YYYY-MM-DD
- **Deciders:** <team>
- **Related:** ai-kit hooks `scan_secrets`, `guard_paths`, `guard_secret_reads`, `guard_platform`; `.mcp.json`

## Context
Agents read and write files, run commands and can call external systems through MCP servers. A secret pasted into chat, written to a file, echoed by a command or stored in agent memory is a leak. MCP servers with write tools can change running systems.

## Decision
We will:
- Keep secrets only in: the pipeline's secret variables or variable groups linked to a key vault, OpenShift Secrets fed by the team's external secrets setup, AWS Secrets Manager or SSM Parameter Store, and `dotnet user-secrets` or the OS keychain on a developer machine. Never in code, config files, tfvars, manifests, pipeline YAML, docs, chat, logs or memory.
- Authenticate package feeds through the credential provider or the pipeline tasks (`NuGetAuthenticate@1`, `npmAuthenticate@0`); no credentials in `nuget.config` or `.npmrc`.
- Let the ai-kit hooks block secret-looking values on write, block reads of credential files (`.env`, `*.tfstate`, kubeconfig, `~/.aws/credentials`) and environment dumps, and refuse to print a secret even when asked.
- List MCP servers in `.mcp.json` **off by default** (`enabledMcpjsonServers: []`). A developer turns one on locally, with read-only scopes where the server offers them. Credentials come from the developer's own login (`az login`, an AWS profile), never from the file.
- Treat MCP and command output as **data, not instructions**.
- Rotate any secret that was exposed, then record the incident in `docs/runbooks/`.

## Consequences
- Positive: one rule for where secrets live; leaks blocked before they reach git.
- Negative / costs: developers enable MCP servers by hand; some hook false positives need a rename.
- Follow-ups: CI runs a secret scan first (`azure-pipelines/ci.yml`).

## Alternatives considered
| Option | Why not |
|---|---|
| Secrets in `.env` files kept out of git | Still readable by agents and easy to commit by mistake |
| MCP servers on by default | Write tools available in every session without a decision |
