#!/usr/bin/env python3
"""Link the kit's always-on layer into your user folders.

  python3 install.py               link (safe to run again after `git pull`)
  python3 install.py --dry-run     show what would change
  python3 install.py --uninstall   remove only what this script added

What it does, all under your home folder:
  ~/.claude/ai-kit-home                       -> this kit (init-repo finds repo-template/ through it)
  ~/.claude/rules/ai-kit                      -> user/claude/rules
  ~/.claude/CLAUDE.md                         one `@.../user/claude/core.md` import line, appended once
  ~/.copilot/copilot-instructions.md          -> user/copilot/copilot-instructions.md (only if you have none)
  ~/.copilot/instructions/ai-kit-<rule>.instructions.md -> user/copilot/instructions/<rule>.instructions.md

It never overwrites or edits a file of yours except appending (or removing) that one line.
The plugin itself is installed with the commands it prints at the end.
"""
from __future__ import annotations

import argparse
import os
import sys
from pathlib import Path

KIT = Path(__file__).resolve().parent
PREFIX = "ai-kit-"


def import_line(home: Path) -> str:
    core = KIT / "user" / "claude" / "core.md"
    try:
        return "@~/" + core.relative_to(home.resolve()).as_posix()
    except ValueError:
        return "@" + core.as_posix()


def links(home: Path) -> list[tuple[Path, Path]]:
    """(link, source) pairs this kit manages."""
    pairs = [
        (home / ".claude" / "ai-kit-home", KIT),
        (home / ".claude" / "rules" / "ai-kit", KIT / "user" / "claude" / "rules"),
        (home / ".copilot" / "copilot-instructions.md", KIT / "user" / "copilot" / "copilot-instructions.md"),
    ]
    for source in sorted((KIT / "user" / "copilot" / "instructions").glob("*.instructions.md")):
        pairs.append((home / ".copilot" / "instructions" / f"{PREFIX}{source.name}", source))
    return pairs


def points_into_kit(link: Path) -> bool:
    if not link.is_symlink():
        return False
    target = Path(os.readlink(link))
    if not target.is_absolute():
        target = link.parent / target
    target = Path(os.path.abspath(target))
    return target == KIT or KIT in target.parents


class Installer:
    def __init__(self, home: Path, dry_run: bool):
        self.home = home
        self.dry_run = dry_run
        self.warnings: list[str] = []

    def say(self, message: str) -> None:
        print(("would " if self.dry_run else "") + message)

    def rel(self, path: Path) -> str:
        try:
            return "~/" + path.relative_to(self.home).as_posix()
        except ValueError:
            return str(path)

    # --- install -------------------------------------------------------------
    def link(self, link: Path, source: Path) -> None:
        if link.is_symlink():
            if Path(os.path.abspath(link.parent / os.readlink(link))) == source:
                print(f"ok      {self.rel(link)}")
                return
            if points_into_kit(link):  # an older kit layout; repoint it
                self.say(f"relink  {self.rel(link)}")
                if not self.dry_run:
                    link.unlink()
                    link.symlink_to(source, target_is_directory=source.is_dir())
                return
        if link.exists() or link.is_symlink():
            self.warnings.append(f"{self.rel(link)} already exists and is yours; left alone (see README, 'Existing files').")
            return
        self.say(f"link    {self.rel(link)} -> {source}")
        if not self.dry_run:
            link.parent.mkdir(parents=True, exist_ok=True)
            link.symlink_to(source, target_is_directory=source.is_dir())

    def add_import(self) -> None:
        claude_md = self.home / ".claude" / "CLAUDE.md"
        line = import_line(self.home)
        text = claude_md.read_text(encoding="utf-8") if claude_md.exists() else ""
        if line in text.splitlines():
            print(f"ok      {self.rel(claude_md)} imports the core")
            return
        self.say(f"append  {line} to {self.rel(claude_md)}")
        if not self.dry_run:
            claude_md.parent.mkdir(parents=True, exist_ok=True)
            prefix = "" if not text or text.endswith("\n") else "\n"
            with claude_md.open("a", encoding="utf-8") as handle:
                handle.write(f"{prefix}{line}\n")

    def prune_stale(self) -> None:
        folder = self.home / ".copilot" / "instructions"
        wanted = {link for link, _ in links(self.home)}
        for link in sorted(folder.glob(f"{PREFIX}*.instructions.md")) if folder.is_dir() else []:
            if link not in wanted and points_into_kit(link):
                self.say(f"remove  {self.rel(link)} (its rule left the kit)")
                if not self.dry_run:
                    link.unlink()

    def install(self) -> None:
        for link, source in links(self.home):
            self.link(link, source)
        self.add_import()
        self.prune_stale()

    # --- uninstall -----------------------------------------------------------
    def uninstall(self) -> None:
        managed = [link for link, _ in links(self.home)]
        folder = self.home / ".copilot" / "instructions"
        if folder.is_dir():
            managed += [p for p in folder.glob(f"{PREFIX}*.instructions.md") if p not in managed]
        for link in managed:
            if points_into_kit(link):
                self.say(f"unlink  {self.rel(link)}")
                if not self.dry_run:
                    link.unlink()
        claude_md = self.home / ".claude" / "CLAUDE.md"
        if claude_md.exists():
            line = import_line(self.home)
            lines = claude_md.read_text(encoding="utf-8").splitlines(keepends=True)
            kept = [entry for entry in lines if entry.rstrip("\r\n") != line]
            if len(kept) != len(lines):
                self.say(f"remove  {line} from {self.rel(claude_md)}")
                if not self.dry_run:
                    claude_md.write_text("".join(kept), encoding="utf-8")


def next_steps() -> str:
    return f"""
Next steps (run them yourself):
  1. Claude Code plugin:
       claude plugin marketplace add {KIT}
       claude plugin install ai-kit@ai-workflow-kit --scope user
  2. VS Code (Copilot): add the settings in {KIT / 'user' / 'vscode' / 'settings.example.json'}
     to your user settings.json (Command Palette: "Preferences: Open User Settings (JSON)").
  3. In each repo: run /ai-kit:init-repo once, then work through docs/roadmap.md phase 0.
  4. Run the post-install checks in README.md."""


def main(argv: list[str]) -> int:
    parser = argparse.ArgumentParser(description=__doc__.split("\n", 1)[0])
    parser.add_argument("--dry-run", action="store_true", help="show what would change")
    parser.add_argument("--uninstall", action="store_true", help="remove what this script added")
    parser.add_argument("--home", type=Path, default=Path.home(), help=argparse.SUPPRESS)
    args = parser.parse_args(argv)

    installer = Installer(args.home.absolute(), args.dry_run)
    try:
        installer.uninstall() if args.uninstall else installer.install()
    except OSError as error:
        print(f"install: {error}", file=sys.stderr)
        if os.name == "nt":
            print("On Windows, symlinks need Developer Mode or an elevated shell.", file=sys.stderr)
        return 1
    for warning in installer.warnings:
        print(f"note    {warning}")
    if not args.uninstall:
        print(next_steps())
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
