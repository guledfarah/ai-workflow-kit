#!/usr/bin/env python3
"""SessionStart hook: a short project snapshot in the agent's context (at most about 10 lines).

Silent in a repo without docs/roadmap.md, so the plugin stays quiet in projects that haven't adopted the kit
(`/ai-kit:init-repo` creates it). Prints the branch, uncommitted files, last commit, roadmap phase, specs by status,
proposed ADRs, whether the read-only legacy folder is present, missing CLIs and, by NAME only, application secrets
visible to the agent's shell. Never prints a value; never fails.
"""
import glob
import os
import re
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _hookio  # noqa: E402

# Application secrets in .NET's environment form (Section__Key). CLI credentials (AWS_*, AZURE_DEVOPS_EXT_PAT,
# GH_TOKEN) are expected in a developer shell and are left alone; scope them read-only instead.
LEAK_NAME = re.compile(r"(?i)^(?:ConnectionStrings__\w+|\w+__(?:\w+__)*(?:ClientSecret|Password|Pwd|ApiKey|"
                       r"Secret|SecretKey|PrivateKey|LicenseKey|Token|AccessKey))$")


def git(root, *args):
    try:
        r = subprocess.run(["git", *args], cwd=root, capture_output=True, text=True, timeout=10)
        return r.stdout.strip() if r.returncode == 0 else ""
    except (OSError, subprocess.SubprocessError):
        return ""


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return ""


def first(pattern, text):
    m = re.search(pattern, text, re.MULTILINE)
    return m.group(1).strip() if m else ""


def snapshot(root, environ):
    roadmap = read(os.path.join(root, "docs", "roadmap.md"))
    if not roadmap:
        return None
    cfg = _hookio.config(root)
    branch = git(root, "branch", "--show-current") or "?"
    dirty = len([line for line in git(root, "status", "--porcelain").splitlines() if line])
    last = git(root, "log", "-1", "--format=%h %s") or "no commits yet"
    phase = first(r"^\*\*Current phase:\*\*\s*(.+)$", roadmap) or "unknown (see docs/roadmap.md)"

    counts = {}
    for spec in sorted(glob.glob(os.path.join(root, "docs", "specs", "*", "spec.md"))):
        status = first(r"^- \*\*Status:\*\*\s*([A-Za-z ]+)", read(spec)) or "Unknown"
        counts[status] = counts.get(status, 0) + 1
    specs = ", ".join(f"{k} {v}" for k, v in counts.items()) or "none"
    adrs = ", ".join(os.path.basename(p)[:4] for p in sorted(glob.glob(os.path.join(root, "docs", "adr", "[0-9]*.md")))
                     if not os.path.basename(p).startswith("0000")
                     and re.search(r"^- \*\*Status:\*\*\s*Proposed", read(p), re.MULTILINE)) or "none"

    lines = [
        f"{os.path.basename(root)} session context",
        f"- Branch: {branch} · uncommitted files: {dirty} · last commit: {last}",
        f"- Roadmap phase: {phase}",
        f"- Specs by status: {specs}",
        f"- Proposed ADRs awaiting decision: {adrs}",
    ]
    present = [p for p in cfg.get("read_only") or [] if os.path.isdir(os.path.join(root, p))]
    if present:
        lines.append("- Legacy (read-only, never edit): " + ", ".join(present))
    elif os.path.isdir(os.path.join(root, "docs", "legacy")):
        lines.append("- Legacy code isn't in this repo: work from docs/legacy/ or read it with kit-sibling")

    origin = git(root, "remote", "get-url", "origin")
    wanted = [("git", "git")]
    if "github.com" in origin:
        wanted.append(("gh", "gh CLI"))
    elif re.search(r"dev\.azure\.com|visualstudio\.com", origin):
        wanted.append(("az", "az CLI (+ azure-devops extension)"))
    if glob.glob(os.path.join(root, "*.sln")) + glob.glob(os.path.join(root, "*.slnx")):
        wanted.append(("dotnet", ".NET SDK"))
    if os.path.isfile(os.path.join(root, "package.json")) or os.path.isfile(os.path.join(root, "web", "package.json")):
        wanted.append(("node", "Node.js"))
    missing = [label for cmd, label in wanted if not shutil.which(cmd)]
    if missing:
        lines.append("- Missing prerequisites: " + ", ".join(missing))

    leaked = sorted(name for name, value in environ.items() if value and LEAK_NAME.match(name))
    if leaked:
        lines.append("- WARNING: application secrets are visible to the agent's shell: " + ", ".join(leaked[:10]) +
                     ". Blank them in .claude/settings.json \"env\" before running tests or the app; never print their "
                     "values.")
    lines.append("- Card or story to build? /ai-kit:implement-card. Next step unclear? /ai-kit:project-status.")
    return "\n".join(lines)


def main():
    try:
        event = _hookio.read_event()
        cwd = (event.cwd if event is not None and event.cwd else None) or os.environ.get("CLAUDE_PROJECT_DIR") \
            or os.getcwd()
        text = snapshot(_hookio.repo_root(cwd), os.environ)
        if text:
            _hookio.context("SessionStart", text)
    except Exception:  # noqa: BLE001 - a snapshot must never stop a session from starting
        pass


if __name__ == "__main__":
    main()
