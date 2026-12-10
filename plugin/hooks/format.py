#!/usr/bin/env python3
"""PostToolUse hook on Edit/Write/MultiEdit: format the file that was just changed. Never blocks.

- *.cs: `dotnet format whitespace <solution> --include <file>` when the repo root has one .sln/.slnx and the SDK is on
  PATH (whitespace only: fast, and it needs no build).
- *.ts, *.html, *.scss, *.css, *.json under a folder with package.json: that folder's own Prettier, then ESLint --fix
  for *.ts and *.html, from node_modules/.bin only. Nothing is downloaded (no npx), so a repo without them is left as is.
Failures are ignored: CI's format check is the gate; this hook only saves a round trip.
"""
import os
import shutil
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _hookio  # noqa: E402

WEB = (".ts", ".mts", ".html", ".scss", ".css", ".json")
LINTED = (".ts", ".mts", ".html")
SKIP_PARTS = {"node_modules", "bin", "obj", "dist", ".angular", ".git"}


def run(cmd, cwd):
    try:
        subprocess.run(cmd, cwd=cwd, capture_output=True, timeout=60)
    except (OSError, subprocess.SubprocessError):
        pass


def package_dir(path, root):
    """The nearest folder at or above path's folder (inside root) holding package.json."""
    folder = os.path.dirname(path)
    while folder.startswith(root):
        if os.path.isfile(os.path.join(folder, "package.json")):
            return folder
        if folder == root:
            break
        folder = os.path.dirname(folder)
    return None


def local_bin(folder, root, name):
    """node_modules/.bin/<name> in folder or a parent up to root (npm workspaces hoist tools to the root)."""
    while folder.startswith(root):
        for candidate in (name, name + ".cmd"):
            path = os.path.join(folder, "node_modules", ".bin", candidate)
            if os.path.isfile(path):
                return path
        if folder == root:
            break
        folder = os.path.dirname(folder)
    return None


def commands(path, root):
    """The format commands for one changed file, as (argv, cwd) pairs."""
    rel_parts = set(os.path.relpath(path, root).replace("\\", "/").split("/"))
    if rel_parts & SKIP_PARTS or not os.path.isfile(path):
        return []
    if path.endswith(".cs"):
        solutions = [n for n in sorted(os.listdir(root)) if n.endswith((".sln", ".slnx"))]
        dotnet = shutil.which("dotnet")
        if len(solutions) == 1 and dotnet:
            return [([dotnet, "format", "whitespace", solutions[0], "--include", path, "--verbosity", "quiet"], root)]
        return []
    if path.endswith(WEB):
        folder = package_dir(path, root)
        if not folder:
            return []
        out = []
        prettier = local_bin(folder, root, "prettier")
        if prettier:
            out.append(([prettier, "--write", "--log-level", "silent", path], folder))
        eslint = local_bin(folder, root, "eslint")
        if eslint and path.endswith(LINTED):
            out.append(([eslint, "--fix", "--no-warn-ignored", path], folder))
        return out
    return []


def main():
    try:
        event = _hookio.read_event()
        if event is None or event.tool not in ("Edit", "Write", "MultiEdit"):
            return
        root = _hookio.repo_root(event.cwd)
        for ti in event.inputs:
            path = ti.get("file_path") or ""
            if not path:
                continue
            path = os.path.abspath(path if os.path.isabs(path) else os.path.join(event.cwd, path))
            if not path.startswith(root + os.sep):
                continue
            for cmd, cwd in commands(path, root):
                run(cmd, cwd)
    except Exception:  # noqa: BLE001 - formatting must never block or fail an edit
        pass


if __name__ == "__main__":
    main()
