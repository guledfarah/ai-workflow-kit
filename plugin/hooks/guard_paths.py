#!/usr/bin/env python3
"""Block writes to files the agent must not change.

PreToolUse hook on Write and Edit (Claude Code and Copilot). Exit 2 blocks the call; the reason goes to the agent.
- read-only folders from `.claude/ai-kit.json` "read_only" (default `legacy/`): the system being migrated;
- Terraform state and variable files (`*.tfstate*`, `*.tfvars` except `*.example.tfvars`), `.terraform/`;
- credentials: kubeconfig, `.kube/`, `.aws/`, `.ssh/`, `.pfx`, `.p12`, `.jks`, `.keystore`, `.env*` (except
  `.env.example`, `.env.sample`, `.env.template`);
- generated output: `node_modules/`, `obj/`, `bin/Debug|Release/`, `.angular/`.
Feed credentials inside nuget.config and .npmrc are caught by scan_secrets.py, which reads the content.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _hookio  # noqa: E402

HOOK = "guard-paths"
STORE_HINT = "Keep real values in user-secrets locally and in the pipeline's or platform's secret store."
RULES = [
    (re.compile(r"(?:^|/)[^/]+\.tfstate(?:\.backup)?$|(?:^|/)\.terraform/"),
     "Terraform state is written only by `terraform` against the remote backend; it holds sensitive values in "
     "plain text."),
    (re.compile(r"(?:^|/)(?![^/]*\.example\.tfvars$)[^/]+\.tfvars(?:\.json)?$"),
     "real *.tfvars files may hold credentials and per-environment values; edit the *.example.tfvars file, and "
     "keep real values in the pipeline's variable groups. " + STORE_HINT),
    (re.compile(r"(?:^|/)(?:\.kube/|\.aws/|\.ssh/)|(?:^|/)[^/]*kubeconfig[^/]*$", re.IGNORECASE),
     "this is a credentials file. " + STORE_HINT),
    (re.compile(r"\.(?:pfx|p12|jks|keystore)$", re.IGNORECASE),
     "certificates and key stores hold private keys. " + STORE_HINT),
    (re.compile(r"(?:^|/)\.env(?:\.(?!example$|sample$|template$)[^/]+)?$"),
     ".env files hold credentials; write .env.example with placeholders instead. " + STORE_HINT),
    (re.compile(r"(?:^|/)(?:node_modules|obj|\.angular)/|(?:^|/)bin/(?:Debug|Release)/"),
     "this is generated output; change the source and rebuild."),
]


def problem(path, root, cfg):
    """Why writing `path` is refused, or None."""
    real = os.path.realpath(path if os.path.isabs(path) else os.path.join(root, path))
    root = os.path.realpath(root)
    for entry in cfg.get("read_only") or []:
        entry = os.path.expanduser(entry)
        base = os.path.realpath(entry if os.path.isabs(entry) else os.path.join(root, entry))
        if real == base or real.startswith(base.rstrip(os.sep) + os.sep):
            return (f"{entry} is read-only (the system being migrated). Record findings under docs/legacy/ "
                    "instead.")
    rel = os.path.relpath(real, root)
    target = (real if rel.startswith("..") else rel).replace(os.sep, "/")
    for rx, why in RULES:
        if rx.search(target):
            return f"{os.path.basename(real)}: {why}"
    return None


def main():
    event = _hookio.read_event()
    if event is None or event.tool not in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        return
    root = _hookio.repo_root(event.cwd)
    cfg = _hookio.config(event.cwd)
    for ti in event.inputs:
        path = ti.get("file_path") or ti.get("notebook_path")
        if isinstance(path, str) and path:
            why = problem(path, root, cfg)
            if why:
                _hookio.block(why, HOOK)


if __name__ == "__main__":
    main()
