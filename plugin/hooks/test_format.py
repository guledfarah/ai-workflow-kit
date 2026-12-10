"""Tests for format.py. Run: python3 -B -I plugin/hooks/test_format.py"""
import json
import os
import stat
import subprocess
import sys
import tempfile
import unittest
from unittest import mock

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import format as fmt  # noqa: E402


def touch(root, rel, text=""):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)
    return path


def fake_tool(root, rel, log):
    """An executable that appends its arguments to log, standing in for prettier or eslint."""
    path = touch(root, rel, f"#!/bin/sh\necho \"$(basename \"$0\") $*\" >> '{log}'\n")
    os.chmod(path, os.stat(path).st_mode | stat.S_IXUSR)
    return path


class Commands(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def test_csharp_needs_one_solution_and_the_sdk(self):
        cs = touch(self.root, "src/MyApp.Api/OrdersController.cs")
        with mock.patch("shutil.which", return_value="/usr/bin/dotnet"):
            self.assertEqual(fmt.commands(cs, self.root), [])
            touch(self.root, "MyApp.slnx")
            (cmd, cwd), = fmt.commands(cs, self.root)
            self.assertEqual(cmd[:4], ["/usr/bin/dotnet", "format", "whitespace", "MyApp.slnx"])
            self.assertEqual((cmd[5], cwd), (cs, self.root))
        with mock.patch("shutil.which", return_value=None):
            self.assertEqual(fmt.commands(cs, self.root), [])

    def test_web_files_use_the_local_tools_only(self):
        ts = touch(self.root, "web/src/app/orders/orders.component.ts")
        scss = touch(self.root, "web/src/app/orders/orders.component.scss")
        self.assertEqual(fmt.commands(ts, self.root), [])
        touch(self.root, "web/package.json", "{}")
        self.assertEqual(fmt.commands(ts, self.root), [])
        prettier = touch(self.root, "node_modules/.bin/prettier")
        eslint = touch(self.root, "web/node_modules/.bin/eslint")
        got = fmt.commands(ts, self.root)
        self.assertEqual([c[0][0] for c in got], [prettier, eslint])
        self.assertEqual({c[1] for c in got}, {os.path.join(self.root, "web")})
        self.assertEqual([c[0][0] for c in fmt.commands(scss, self.root)], [prettier])

    def test_generated_and_other_files_are_skipped(self):
        touch(self.root, "web/package.json", "{}")
        touch(self.root, "web/node_modules/.bin/prettier")
        for rel in ("web/dist/main.js", "web/node_modules/x/index.ts", "src/A/obj/x.cs", "README.md", "a.py"):
            self.assertEqual(fmt.commands(touch(self.root, rel), self.root), [], rel)


class Hook(unittest.TestCase):
    def test_runs_the_tools_and_prints_nothing(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            os.makedirs(os.path.join(root, ".git"))
            log = os.path.join(root, "log.txt")
            touch(root, "web/package.json", "{}")
            fake_tool(root, "web/node_modules/.bin/prettier", log)
            fake_tool(root, "web/node_modules/.bin/eslint", log)
            touch(root, "web/src/a.ts", "export const a=1")
            for payload in ({"tool_name": "Edit", "cwd": root, "tool_input": {"file_path": "web/src/a.ts"}},
                            {"toolName": "replace_string_in_file", "cwd": root, "toolArgs": {"filePath": os.path.join(
                                root, "web/src/a.ts")}}):
                r = subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "format.py")],
                                   input=json.dumps(payload), capture_output=True, text=True, timeout=30)
                self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
            with open(log, encoding="utf-8") as f:
                runs = f.read().splitlines()
            self.assertEqual(len(runs), 4, runs)
            self.assertTrue(runs[0].startswith("prettier --write"), runs)
            self.assertTrue(runs[1].startswith("eslint --fix"), runs)

    def test_bad_input_and_files_outside_the_repo_are_ignored(self):
        for payload in ("not json", json.dumps({"tool_name": "Write", "cwd": "/tmp",
                                                "tool_input": {"file_path": "/etc/hosts"}})):
            r = subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "format.py")], input=payload,
                               capture_output=True, text=True, timeout=30)
            self.assertEqual((r.returncode, r.stdout), (0, ""))


if __name__ == "__main__":
    unittest.main(verbosity=1)
