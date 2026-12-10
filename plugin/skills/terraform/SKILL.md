---
name: terraform
description: Write and review Terraform for AWS (DynamoDB, Lambda, IAM, SQS, S3, MSK access) and any other providers the team uses. Covers module layout, remote state with locking, environments, variables without secrets, fmt/validate/tflint/checkov, plan reviewed in the PR, apply only by a human or a gated pipeline, drift detection, imports and moved blocks, and provider upgrades. Use for any .tf change or infrastructure question.
---
# Terraform

**Agents write `.tf` and run `fmt`, `validate`, `init -backend=false` and read-only `plan`. They never run `apply`, `destroy`, `import` against real state, or `state` writes.** `guard-platform` asks before `apply` and blocks `destroy`. `guard-paths` blocks reading `*.tfstate` and `*.tfvars` (except `*.example.tfvars`).

## Layout
```
infra/
  modules/<name>/        main.tf variables.tf outputs.tf versions.tf README.md
  envs/<env>/            main.tf (module calls) backend.tf providers.tf <env>.example.tfvars
```
Or the team's layout (Terragrunt, workspaces); follow the repo.
- Pin `required_version` and providers (`~> x.y`); commit `.terraform.lock.hcl`.
- Remote state (S3 + DynamoDB lock or S3 native locking, or the team's backend) per environment; never local state for shared infrastructure.
- Variables typed and described, with `validation` blocks; `sensitive = true` on anything secret-like. **No secret values in `.tf` or tfvars**: reference Secrets Manager/SSM by name, or let the pipeline inject them.
- Tags on every resource (owner, service, environment) through provider `default_tags`.
- Names from variables, never hard-coded account IDs or ARNs (use data sources).

## Changes
1. Edit; `terraform fmt -recursive`; `terraform validate`; `tflint`; `checkov` (or the team's scanner).
2. `terraform plan` (read-only) where credentials allow, or rely on the pipeline's plan; put the plan summary in the PR (adds/changes/destroys; call out any **replace**).
3. Renames use `moved {}` blocks; adopting existing resources uses `import {}` blocks reviewed in the PR, never ad-hoc `terraform import`.
4. Apply happens in the pipeline's gated stage after approval (`azure-pipelines`), or by the user.

## Review checklist (platform-reviewer)
No destroy/replace on stateful resources (DynamoDB tables, S3 buckets) without `prevent_destroy` reasoning · least-privilege IAM (no `*` actions or resources) · encryption and PITR on · no public S3 · no secrets in code, outputs or state-visible attributes · tags · pinned versions · `moved`/`import` blocks instead of manual state edits.

## Drift
`maintain` runs `terraform plan -detailed-exitcode` (exit 2 = drift) per environment and reports; fixing drift is a PR, never an ad-hoc apply.
