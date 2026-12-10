#!/usr/bin/env python3
"""Block shell commands that would print secret VALUES into the session.

PreToolUse hook on Bash (Claude Code; Copilot's terminal and PowerShell tools are normalised to Bash). Exit 2 blocks
the call; the command text is never echoed. Covers environment dumps, user-secrets, keychains, container and pod
environments, credential files, cloud CLIs that print tokens or secret values (AWS, Azure, OpenShift/Kubernetes,
GitHub), Terraform state and outputs, and echoing secret-named variables.
Names stay readable: `env | cut -d= -f1`, `printenv | cut -d= -f1`, `dotnet user-secrets list | cut -d= -f1`.
Presence checks stay possible: `[ -n "$NAME" ] && echo set`.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _hookio  # noqa: E402

HOOK = "guard-secret-reads"

# Names-only forms are removed first, so what is left is checked for value-printing commands.
NAMES_ONLY = re.compile(
    r"\b(?:env|printenv|dotnet\s+user-secrets\s+list(?:\s+--?[\w-]+(?:\s+\S+)?)*)\s*\|\s*cut\s+-d\s*['\"]?=['\"]?\s+-f\s*1\b")

SEP = r"(?:^|[;&|(`'\"]|\$\()\s*"
END = r"\s*(?:$|[|;&>)`'\"])"
# A variable whose name says it holds a secret: $X, ${X} or PowerShell's $env:X.
SECRET_VAR = (r"(?:\$\{?|\$env:)[A-Za-z0-9_]*(?i:token|secret|password|passwd|_key\b|apikey|credential|"
              r"connectionstrings__|_pat\b)")
USER_FILE = r"(?:~|\$HOME|\$\{HOME\}|\$env:USERPROFILE|\$env:HOME)[/\\]"
READER = r"\b(?:cat|less|more|head|tail|bat|type|Get-Content|gc|grep|rg|sed|awk|strings|xxd|od)\b[^|;&]*"
NOT_SAMPLE = r"(?!\.(?:example|sample|template)\b)"

RULES = [
    ("an environment dump (printenv)", SEP + r"printenv\b"),
    ("an environment dump (env)", SEP + r"env" + END),
    ("an environment dump (set/export -p/declare)",
     SEP + r"(?:set|export\s+-p|declare\s+-[a-zA-Z]*[xp][a-zA-Z]*)" + END),
    ("an environment dump (PowerShell env: drive)",
     r"\b(?:Get-ChildItem|gci|dir|ls|Get-Item)\s+env:(?:\\|/)?\*?" + END + r"|\[Environment\]::GetEnvironmentVariables\(\)"),
    ("a process environment read", r"/proc/\S*/environ|\bps\b[^|;&]*\s-?[a-zA-Z]*eww\b"),
    ("a user-secrets listing with values", r"\bdotnet\s+user-secrets\s+list\b"),
    ("a user-secrets file", r"usersecrets|UserSecrets[/\\]|secrets\.json"),
    ("a keychain password", r"\bsecurity\s+(?:find-(?:generic|internet)-password\b[^|;&]*\s-[a-zA-Z]*[wg]|dump-keychain\b)"),
    ("a credential helper read", r"\bgit\s+credential(?:-\w+)?\s+(?:fill|get)\b"),
    ("container configuration with values",
     r"\b(?:docker|podman)(?:-compose|\s+compose)\b[^|;&]*\bconfig\b|\b(?:docker|podman)\s+(?:container\s+)?inspect\b"),
    ("a container or pod environment dump",
     r"\b(?:docker|podman|kubectl|oc)(?:\s+compose)?\s+exec\b[^|;&]*\b(?:env|printenv)\b"
     r"|\b(?:oc|kubectl)\s+set\s+env\b[^|;&]*--list\b"),
    ("a Kubernetes or OpenShift secret read",
     r"\b(?:oc|kubectl)\s+get\s+secrets?\b[^|;&]*(?:-o|--output)[\s=]*(?:ya?ml|json|jsonpath|go-template|custom-columns)"
     r"|\b(?:oc|kubectl)\s+get\s+secrets?/\S+[^|;&]*(?:-o|--output)[\s=]*\w"
     r"|\boc\s+extract\b|\b(?:oc|kubectl)\s+config\s+view\b[^|;&]*--raw|\boc\s+whoami\b[^|;&]*(?:\s-t\b|--show-token)"),
    ("an AWS credential or secret read",
     r"\baws\s+configure\s+(?:get\s+\S*(?:secret|session_token|access_key)|export-credentials)\b"
     r"|\baws\s+secretsmanager\s+get-secret-value\b|\baws\s+ssm\s+get-parameters?(?:-by-path)?\b[^|;&]*--with-decryption"
     r"|\baws\s+sts\s+(?:get-session-token|assume-role\S*)\b|\baws\s+ecr\s+get-login-password\b"
     r"|\baws\s+codeartifact\s+get-authorization-token\b"),
    ("an Azure token or secret read",
     r"\baz\s+account\s+get-access-token\b|\baz\s+keyvault\s+secret\s+(?:show|download)\b"
     r"|\baz\s+ad\s+sp\s+create-for-rbac\b|\baz\s+ad\s+(?:app|sp)\s+credential\s+reset\b"),
    ("a GitHub token read", r"\bgh\s+auth\s+token\b|\bgh\s+auth\s+status\b[^|;&]*(?:\s-t\b|--show-token)"),
    ("Terraform state or outputs with values",
     r"\bterraform\s+(?:output\b[^|;&]*-(?:json|raw)\b|state\s+pull\b|show\b[^|;&]*-json\b)"),
    ("a credentials file", r"\.aws[/\\]credentials\b|\.kube[/\\]config\b|\.docker[/\\]config\.json\b|\.netrc\b"
     r"|\.git-credentials\b|\.nuget[/\\]NuGet[/\\]NuGet\.Config\b|" + USER_FILE + r"\.npmrc\b"),
    ("a .env file read", READER + r"(?:^|[\s/\\'\"])\.env" + NOT_SAMPLE + r"(?:\.\w+)?\b"),
    ("printing a secret variable",
     r"\b(?:echo|printf|print|Write-Output|Write-Host|Write-Information)\b[^|;&]*" + SECRET_VAR),
]
RULES = [(name, re.compile(pattern)) for name, pattern in RULES]


def violation(command):
    """The name of the first value-printing pattern in command, or None."""
    rest = NAMES_ONLY.sub(" ", command)
    for name, rx in RULES:
        if rx.search(rest):
            return name
    return None


def main():
    event = _hookio.read_event()
    if event is None or event.tool != "Bash" or not event.command:
        return
    name = violation(event.command)
    if name:
        _hookio.block(f"the command looks like {name}, which would print secret values into the session. Names are "
                      "fine (`env | cut -d= -f1`, `dotnet user-secrets list | cut -d= -f1`, `oc describe secret x`), "
                      "and so is a presence check: [ -n \"$NAME\" ] && echo set.", HOOK)


if __name__ == "__main__":
    main()
