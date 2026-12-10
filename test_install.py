#!/usr/bin/env python3
"""Tests for install.py, always against a temporary home folder.

  python3 -B -I test_install.py
"""
from __future__ import annotations

import importlib.util
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

KIT = Path(__file__).resolve().parent
SCRIPT = KIT / "install.py"
spec = importlib.util.spec_from_file_location("kit_install", SCRIPT)
install = importlib.util.module_from_spec(spec)
spec.loader.exec_module(install)

RULES = sorted((KIT / "user" / "copilot" / "instructions").glob("*.instructions.md"))


class InstallTests(unittest.TestCase):
    def setUp(self):
        self._tmp = tempfile.TemporaryDirectory()
        self.home = Path(self._tmp.name).resolve()

    def tearDown(self):
        self._tmp.cleanup()

    def run_install(self, *args: str) -> str:
        result = subprocess.run(
            [sys.executable, "-B", "-I", str(SCRIPT), "--home", str(self.home), *args],
            capture_output=True, text=True, check=False,
        )
        self.assertEqual(result.returncode, 0, result.stderr)
        return result.stdout

    def claude_md(self) -> str:
        path = self.home / ".claude" / "CLAUDE.md"
        return path.read_text(encoding="utf-8") if path.exists() else ""

    def line(self) -> str:
        return install.import_line(self.home)

    def test_fresh_install_links_everything_and_imports_once(self):
        self.run_install()
        self.assertEqual(Path(os.readlink(self.home / ".claude" / "ai-kit-home")), KIT)
        self.assertEqual(Path(os.readlink(self.home / ".claude" / "rules" / "ai-kit")), KIT / "user" / "claude" / "rules")
        self.assertTrue((self.home / ".claude" / "rules" / "ai-kit" / "angular.md").is_file())
        self.assertTrue((self.home / ".copilot" / "copilot-instructions.md").is_symlink())
        linked = sorted((self.home / ".copilot" / "instructions").glob("ai-kit-*.instructions.md"))
        self.assertEqual(len(linked), len(RULES))
        self.assertTrue(all(p.is_file() for p in linked))
        self.assertEqual(self.claude_md().splitlines().count(self.line()), 1)

    def test_second_run_changes_nothing(self):
        self.run_install()
        before = self.claude_md()
        out = self.run_install()
        self.assertEqual(self.claude_md(), before)
        self.assertNotIn("link    ", out)
        self.assertNotIn("append", out)

    def test_existing_user_files_are_kept(self):
        (self.home / ".claude").mkdir()
        (self.home / ".claude" / "CLAUDE.md").write_text("# mine\nno trailing newline", encoding="utf-8")
        (self.home / ".copilot").mkdir()
        mine = self.home / ".copilot" / "copilot-instructions.md"
        mine.write_text("my copilot rules\n", encoding="utf-8")
        out = self.run_install()
        self.assertEqual(self.claude_md(), f"# mine\nno trailing newline\n{self.line()}\n")
        self.assertFalse(mine.is_symlink())
        self.assertEqual(mine.read_text(encoding="utf-8"), "my copilot rules\n")
        self.assertIn("already exists and is yours", out)

    def test_dry_run_changes_nothing(self):
        out = self.run_install("--dry-run")
        self.assertIn("would link", out)
        self.assertEqual(list(self.home.iterdir()), [])

    def test_uninstall_removes_only_what_install_added(self):
        (self.home / ".claude").mkdir()
        (self.home / ".claude" / "CLAUDE.md").write_text("# mine\n", encoding="utf-8")
        own = self.home / ".copilot" / "instructions" / "mine.instructions.md"
        own.parent.mkdir(parents=True)
        own.write_text("mine\n", encoding="utf-8")
        self.run_install()
        self.run_install("--uninstall")
        self.assertEqual(self.claude_md(), "# mine\n")
        self.assertFalse((self.home / ".claude" / "ai-kit-home").is_symlink())
        self.assertFalse((self.home / ".claude" / "rules" / "ai-kit").is_symlink())
        self.assertFalse((self.home / ".copilot" / "copilot-instructions.md").exists())
        self.assertEqual([p.name for p in own.parent.iterdir()], ["mine.instructions.md"])

    def test_link_into_the_kit_for_a_removed_rule_is_pruned(self):
        stale = self.home / ".copilot" / "instructions" / "ai-kit-gone.instructions.md"
        stale.parent.mkdir(parents=True)
        stale.symlink_to(KIT / "user" / "copilot" / "instructions" / "gone.instructions.md")
        self.run_install()
        self.assertFalse(stale.is_symlink())

    def test_foreign_symlink_is_left_alone(self):
        elsewhere = self.home / "elsewhere.md"
        elsewhere.write_text("x\n", encoding="utf-8")
        link = self.home / ".copilot" / "copilot-instructions.md"
        link.parent.mkdir(parents=True)
        link.symlink_to(elsewhere)
        out = self.run_install()
        self.assertEqual(Path(os.readlink(link)), elsewhere)
        self.assertIn("left alone", out)
        self.run_install("--uninstall")
        self.assertTrue(link.is_symlink())

    def test_import_line_uses_tilde_when_kit_is_under_home(self):
        self.assertEqual(install.import_line(KIT.parent), f"@~/{KIT.name}/user/claude/core.md")
        self.assertEqual(install.import_line(self.home), f"@{(KIT / 'user' / 'claude' / 'core.md').as_posix()}")


if __name__ == "__main__":
    unittest.main(verbosity=1)
