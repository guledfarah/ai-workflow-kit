#!/usr/bin/env python3
"""Block new file content that looks like a real secret.

PreToolUse hook on Write and Edit (Claude Code and Copilot). Exit 2 blocks the call; the matched value is never
echoed. Catches private keys; GitHub, OpenAI/Anthropic, AWS, Slack, Google and Azure DevOps tokens; OpenShift and
kubeconfig tokens; Splunk HEC, observability (X-SF-Token) and splunk-rum CLI tokens; .npmrc and nuget.config feed
credentials; connection-string passwords; JSON secret values; bearer tokens and UPPER_CASE secret assignments.
Placeholders such as <secret>, ${ENV_VAR}, $(Var), %VAR%, ***, "" and changeme pass. The Splunk RUM access token
(`rumAccessToken`) is public by design (it ships in the browser bundle), so it is deliberately not flagged.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _hookio  # noqa: E402

HOOK = "scan-secrets"
PLACEHOLDER = re.compile(
    r"^(?:<[^>]*>|\*+|x{3,}|\.{3}|change[-_]?me|placeholder|example\w*|redacted|secret|password|"
    r"your[-_ ]?[\w-]*|replace[\w-]*|todo|dummy|test\w*|dev|local\w*|not[-_]?set|none|null|false|true)$",
    re.IGNORECASE)


def is_placeholder(value):
    v = value.strip().strip("`\\\"' ")
    if len(v) < 4:
        return True
    if v[0] in "${<%*[" or v.startswith("@"):
        return True  # ${ENV}, $(Var), $Var, {{template}}, <secret>, %VAR%, ***, [redacted], @Model.X
    return bool(PLACEHOLDER.match(v))


RULES = [
    ("private key", re.compile(r"-----BEGIN (?:RSA |EC |DSA |OPENSSH |PGP |ENCRYPTED )?PRIVATE KEY-----"), None),
    # ghs_ installation tokens may be stateless JWTs with '.', '-' and '_'.
    ("GitHub token", re.compile(r"\b(?:ghp|gho|ghu|ghr)_[A-Za-z0-9]{30,}\b|\bghs_[A-Za-z0-9._-]{30,}"
                                r"|\bgithub_pat_[A-Za-z0-9_]{40,}\b"), None),
    ("API key", re.compile(r"\bsk-(?:ant-|proj-|live-|test-)?[A-Za-z0-9_\-]{20,}"), None),
    ("AWS access key", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b"), None),
    ("AWS secret key", re.compile(r"(?i)aws_secret_access_key\s*[:=]\s*[\"']?([A-Za-z0-9/+=]{40})\b"), 1),
    ("Slack token", re.compile(r"\bxox[abprs]-[A-Za-z0-9-]{10,}"), None),
    ("Google API key", re.compile(r"\bAIza[0-9A-Za-z_\-]{35}\b"), None),
    ("Azure DevOps personal access token", re.compile(r"\b[A-Za-z0-9]{76}AZDO[A-Za-z0-9]{4}\b"), None),
    ("Azure DevOps personal access token",
     re.compile(r"(?i)(?:\bpat|personal[-_ ]?access[-_ ]?token|azure_devops_ext_pat)\W{0,3}[:=]\W{0,3}([a-z2-7]{52})\b"), 1),
    ("OpenShift token", re.compile(r"\bsha256~[A-Za-z0-9_\-]{43}\b"), None),
    ("kubeconfig credential",
     re.compile(r"(?m)^\s*(?:token|id-token|client-key-data|client-certificate-data)\s*:\s*[\"']?([^\s\"']{20,})"), 1),
    ("Splunk HEC token", re.compile(r"(?i)\bSplunk\s+([0-9a-f]{8}-(?:[0-9a-f]{4}-){3}[0-9a-f]{12})\b"), 1),
    ("Splunk observability token", re.compile(r"(?i)\bX-SF-TOKEN[\"']?\s*[:=]\s*[\"']?([A-Za-z0-9_\-]{16,})"), 1),
    ("splunk-rum CLI token", re.compile(r"(?i)splunk-rum\b[^\n]*--token[= ]+[\"']?([^\s\"']+)"), 1),
    ("npm registry credential", re.compile(r"(?i)(?:_authToken|_auth|_password)\s*=\s*[\"']?([^\s\"']+)"), 1),
    ("NuGet feed password",
     re.compile(r"(?i)<add\s+key=\"(?:ClearTextPassword|Password)\"\s+value=\"([^\"]*)\""), 1),
    ("connection-string password", re.compile(r"(?i)(?:^|[;\"'\s(])(?:password|pwd)=[`\\]*[\"']?([^;\"'`\s<>)]*)"), 1),
    ("JSON secret value",
     re.compile(r"(?i)\"(?:password|clientsecret|client_secret|apikey|api_key|secret|token|accesstoken|hectoken|hec_token)\"\s*:\s*\"([^\"]*)\""), 1),
    ("bearer token", re.compile(r"\bBearer\s+([A-Za-z0-9\-._~+/]{20,}=*)"), 1),
    ("secret assignment",
     re.compile(r"\b[A-Z0-9_]*(?:PASSWORD|SECRET|API_KEY|APIKEY|TOKEN)[A-Z0-9_]*\s*[:=]\s*[\"']?([^\s\"'#,}]+)"), 1),
]


def find(text):
    """(rule name, line) of the first secret-looking value in text, or None."""
    for name, rx, group in RULES:
        for m in rx.finditer(text):
            if group is not None and is_placeholder(m.group(group)):
                continue
            return name, text.count("\n", 0, m.start()) + 1
    return None


def new_text(ti):
    pieces = [ti[k] for k in ("content", "new_string", "new_source") if isinstance(ti.get(k), str)]
    pieces += [e["new_string"] for e in ti.get("edits") or [] if isinstance(e, dict) and isinstance(e.get("new_string"), str)]
    return "\n".join(pieces)


def main():
    event = _hookio.read_event()
    if event is None or event.tool not in ("Write", "Edit", "MultiEdit", "NotebookEdit"):
        return
    for ti in event.inputs:
        hit = find(new_text(ti))
        if hit:
            path = ti.get("file_path") or ti.get("notebook_path") or "(unknown file)"
            _hookio.block(f"possible {hit[0]} in {path} (line {hit[1]} of the new content). Use a placeholder such "
                          "as <secret> or ${ENV_VAR}; real values belong in user-secrets locally, the pipeline's "
                          "secret store (variable groups, Key Vault, GitHub secrets) or the platform's secret manager "
                          "(OpenShift Secrets, AWS Secrets Manager). If this is a false positive, rewrite it as an "
                          "obvious placeholder.", HOOK)


if __name__ == "__main__":
    main()
