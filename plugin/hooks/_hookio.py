"""Shared hook input and output for Claude Code, VS Code Copilot and the Copilot CLI.

Every ai-kit hook reads its payload through `read_event` and answers through `respond` or `block`, so one script
serves all three clients:

- Claude Code and VS Code Copilot send `tool_name` / `tool_input` and read `hookSpecificOutput`.
- The Copilot CLI sends `toolName` / `toolArgs` (toolArgs may be a JSON string) and reads a top-level
  `permissionDecision`.

Tool names and arguments are normalised to Claude's (`Bash`, `Read`, `Write`, `Edit`, `file_path`, `content`,
`old_string`, `new_string`). An `apply_patch` body becomes one Edit input per file holding the added lines.
Repo settings come from `.claude/ai-kit.json` (see repo-template), merged over DEFAULTS.
"""
import json
import os
import re
import sys

TOOL = {
    "bash": "Bash", "powershell": "Bash", "run_in_terminal": "Bash", "view": "Read", "read_file": "Read",
    "create": "Write", "create_file": "Write", "edit": "Edit", "str_replace_editor": "Edit", "apply_patch": "Edit",
    "replace_string_in_file": "Edit", "insert_edit_into_file": "Edit", "grep": "Grep", "rg": "Grep", "glob": "Glob",
    "web_fetch": "WebFetch", "web_search": "WebSearch", "task": "Agent",
}

DEFAULTS = {
    "main": "main",
    # Checks (GitHub check-run names) that must be green on the head commit before a merge.
    "checks": ["ci"],
    # Reviewers that need a line in the PR body's `## Reviews (<sha>)` section.
    "reviewers": ["code-reviewer", "security-auditor", "db-specialist", "ux-a11y-reviewer", "platform-reviewer"],
    # Extra protected paths (regex, matched from the repo root) on top of guard_git.PROTECTED.
    "protected": [],
    # Read-only folders (the legacy system being migrated).
    "read_only": ["legacy/"],
    # GitHub only: the deploy workflow whose last run on main must be green before a merge ("" to skip).
    "deploy_workflow": "",
    # Where allowed platform changes are journalled ("" to turn the journal off).
    "journal": "docs/ops/journal.md",
}


class Event:
    def __init__(self, tool, inputs, cwd, fmt, event_name):
        self.tool, self.inputs, self.cwd, self.fmt, self.event_name = tool, inputs, cwd, fmt, event_name

    @property
    def input(self):
        return self.inputs[0] if self.inputs else {}

    @property
    def command(self):
        command = self.input.get("command")
        return command if isinstance(command, str) else None


def patch_files(patch):
    """Split an apply_patch body into (path, added text) pairs."""
    files, path, added = [], None, []
    for line in patch.splitlines():
        header = re.match(r"^\*\*\* (?:Add|Update|Delete) File: (.+)$", line)
        if header:
            if path:
                files.append((path, "\n".join(added)))
            path, added = header.group(1).strip(), []
        elif path and line.startswith("+"):
            added.append(line[1:])
    if path:
        files.append((path, "\n".join(added)))
    return files


def normalise(tool, raw):
    """Claude-shaped tool_input dicts: one per file for a multi-file patch."""
    if isinstance(raw, str):
        try:
            raw = json.loads(raw)
        except ValueError:
            raw = {"patch": raw} if tool == "Edit" else {"command": raw}
    ti = dict(raw) if isinstance(raw, dict) else {}
    if tool in ("Read", "Write", "Edit") and "file_path" not in ti:
        for key in ("path", "filePath", "file"):
            if isinstance(ti.get(key), str):
                ti["file_path"] = ti[key]
                break
    if tool == "Write" and "content" not in ti and isinstance(ti.get("file_text"), str):
        ti["content"] = ti["file_text"]
    if tool == "Edit":
        if "old_string" not in ti and "old_str" in ti:
            ti["old_string"] = ti["old_str"]
        if "new_string" not in ti:
            for key in ("new_str", "code", "newString"):
                if isinstance(ti.get(key), str):
                    ti["new_string"] = ti[key]
                    break
        patch = ti.get("patch") or ti.get("input")
        if "file_path" not in ti and isinstance(patch, str):
            return [dict(ti, file_path=p, new_string=text) for p, text in patch_files(patch)] or [ti]
    return [ti]


def parse(data):
    """An Event from a decoded payload, or None when it isn't a tool event."""
    if not isinstance(data, dict):
        return None
    cwd = data.get("cwd") or os.getcwd()
    event_name = data.get("hook_event_name") or data.get("hookEventName") or "PreToolUse"
    if "tool_name" in data:
        tool = data["tool_name"]
        tool = TOOL.get(tool, tool)
        return Event(tool, normalise(tool, data.get("tool_input") or {}), cwd, "claude", event_name)
    if "toolName" in data:
        tool = TOOL.get(data["toolName"], data["toolName"])
        return Event(tool, normalise(tool, data.get("toolArgs") or {}), cwd, "copilot", event_name)
    return Event("", [{}], cwd, "claude", event_name)


def read_event(stream=None):
    """The Event on stdin. Unreadable input yields None; callers treat that as "ask"."""
    try:
        return parse(json.loads((stream or sys.stdin).read() or "{}"))
    except ValueError:
        return None


def respond(event, decision, reason, hook):
    """Print a PreToolUse decision (allow, ask or deny) in the format the client sent."""
    reason = f"{hook}: {reason}"
    if event is not None and event.fmt == "copilot":
        print(json.dumps({"permissionDecision": decision, "permissionDecisionReason": reason}))
    else:
        print(json.dumps({"hookSpecificOutput": {"hookEventName": "PreToolUse", "permissionDecision": decision,
                                                 "permissionDecisionReason": reason}}))


def block(reason, hook):
    """Block the tool call in every client: the reason on stderr, exit code 2."""
    print(f"BLOCKED by {hook}: {reason}", file=sys.stderr)
    sys.exit(2)


def context(event_name, text):
    """Print extra context for SessionStart or UserPromptSubmit."""
    print(json.dumps({"hookSpecificOutput": {"hookEventName": event_name, "additionalContext": text}}))


def repo_root(cwd):
    """The nearest folder at or above cwd holding .git, else cwd."""
    path = os.path.abspath(cwd)
    while True:
        if os.path.exists(os.path.join(path, ".git")):
            return path
        parent = os.path.dirname(path)
        if parent == path:
            return os.path.abspath(cwd)
        path = parent


def config(cwd):
    """DEFAULTS merged with the repo's .claude/ai-kit.json (unknown keys are ignored)."""
    merged = dict(DEFAULTS)
    try:
        with open(os.path.join(repo_root(cwd), ".claude", "ai-kit.json"), encoding="utf-8") as f:
            data = json.load(f)
        merged.update({k: v for k, v in data.items() if k in DEFAULTS})
    except (OSError, ValueError, AttributeError):
        pass
    return merged


def run_guard(hook, decide):
    """Common main(): read the event, call decide(event) -> (decision, reason) | None, answer. Errors ask."""
    event = read_event()
    try:
        result = ("ask", "the hook input could not be read.") if event is None else decide(event)
    except Exception as error:  # noqa: BLE001 - anything unexpected must ask, never allow
        result = ("ask", f"the check failed ({type(error).__name__}), so review this yourself.")
    if result:
        respond(event, result[0], result[1], hook)
