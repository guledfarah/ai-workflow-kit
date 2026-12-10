---
paths:
  - "infra/**"
  - "**/*.tf"
  - "**/*.tfvars"
---
# Terraform rules
- **Agents never `apply`, `destroy`, `import` or touch state.** They write code, run `fmt`, `validate`, `tflint` and `checkov`, and put the `plan` output in the PR; a human or a gated pipeline applies.
- Layout: `infra/modules/<name>` and `infra/envs/<env>`; remote state with locking; `required_version` and providers pinned; `.terraform.lock.hcl` committed.
- Use `moved` and `import` blocks instead of state commands. Never destroy or replace a stateful resource (table, bucket, queue) without the user's explicit intent in the brief; set `prevent_destroy` on them.
- No secrets in `.tf`, tfvars or outputs; reference Secrets Manager or SSM. Only `*.example.tfvars` is committed with values.
- `default_tags` on the provider; typed variables with descriptions and validation; no hard-coded account IDs, ARNs or regions in modules.
- IAM least privilege: no `*` actions or resources; one role per function or service.
- DynamoDB: PITR and encryption on, TTL where the design uses it. Lambda: alias-based rollout, log retention set.
