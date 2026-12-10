"""Tests for _hookio.py and hooks.json. Run: python3 -B -I plugin/hooks/test_hookio.py"""
import contextlib
import io
import json
import os
import re
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _hookio as h  # noqa: E402


class Parse(unittest.TestCase):
    def test_claude_payload(self):
        e = h.parse({"tool_name": "Write", "cwd": "/r", "tool_input": {"file_path": "a.ts", "content": "x"}})
        self.assertEqual((e.tool, e.fmt, e.cwd, e.event_name), ("Write", "claude", "/r", "PreToolUse"))
        self.assertEqual(e.input["content"], "x")

    def test_copilot_payload_is_normalised(self):
        e = h.parse({"toolName": "create_file", "toolArgs": json.dumps({"filePath": "a.ts", "file_text": "x"})})
        self.assertEqual((e.tool, e.fmt, e.input["file_path"], e.input["content"]), ("Write", "copilot", "a.ts", "x"))
        e = h.parse({"toolName": "run_in_terminal", "toolArgs": {"command": "git status"}})
        self.assertEqual((e.tool, e.command), ("Bash", "git status"))
        e = h.parse({"tool_name": "replace_string_in_file", "tool_input": {"filePath": "b.ts", "newString": "y"}})
        self.assertEqual((e.tool, e.input["file_path"], e.input["new_string"]), ("Edit", "b.ts", "y"))

    def test_apply_patch_becomes_one_edit_per_file(self):
        patch = "\n".join(["*** Begin Patch", "*** Update File: a.ts", "-old", "+new a", "*** Add File: b.ts",
                           "+line 1", "+line 2", "*** End Patch"])
        e = h.parse({"toolName": "apply_patch", "toolArgs": patch})
        self.assertEqual([(ti["file_path"], ti["new_string"]) for ti in e.inputs],
                         [("a.ts", "new a"), ("b.ts", "line 1\nline 2")])

    def test_non_tool_events_and_bad_input(self):
        e = h.parse({"hook_event_name": "SessionStart", "cwd": "/r"})
        self.assertEqual((e.tool, e.event_name, e.command), ("", "SessionStart", None))
        self.assertIsNone(h.parse([]))
        self.assertIsNone(h.read_event(io.StringIO("not json")))
        self.assertEqual(h.read_event(io.StringIO("")).tool, "")


class Output(unittest.TestCase):
    def capture(self, fn, *args):
        out = io.StringIO()
        with contextlib.redirect_stdout(out):
            fn(*args)
        return json.loads(out.getvalue())

    def test_respond_in_the_client_format(self):
        claude = h.parse({"tool_name": "Bash", "tool_input": {"command": "x"}})
        copilot = h.parse({"toolName": "bash", "toolArgs": {"command": "x"}})
        self.assertEqual(self.capture(h.respond, claude, "ask", "why", "g")["hookSpecificOutput"]["permissionDecision"],
                         "ask")
        self.assertEqual(self.capture(h.respond, copilot, "deny", "why", "g"),
                         {"permissionDecision": "deny", "permissionDecisionReason": "g: why"})
        self.assertIn("hookSpecificOutput", self.capture(h.respond, None, "ask", "why", "g"))

    def test_context(self):
        out = self.capture(h.context, "SessionStart", "hello")
        self.assertEqual(out, {"hookSpecificOutput": {"hookEventName": "SessionStart", "additionalContext": "hello"}})

    def test_run_guard_asks_on_errors(self):
        def broken(_):
            raise RuntimeError("boom")
        for stdin, decide in (("not json", lambda e: ("allow", "ok")), (json.dumps({"tool_name": "Bash"}), broken)):
            out, old = io.StringIO(), sys.stdin
            sys.stdin = io.StringIO(stdin)
            try:
                with contextlib.redirect_stdout(out):
                    h.run_guard("g", decide)
            finally:
                sys.stdin = old
            self.assertEqual(json.loads(out.getvalue())["hookSpecificOutput"]["permissionDecision"], "ask")


class Repo(unittest.TestCase):
    def test_repo_root_and_config(self):
        with tempfile.TemporaryDirectory() as tmp:
            root = os.path.realpath(tmp)
            sub = os.path.join(root, "src", "a")
            os.makedirs(sub)
            self.assertEqual(h.repo_root(sub), sub)
            os.makedirs(os.path.join(root, ".git"))
            self.assertEqual(h.repo_root(sub), root)
            self.assertEqual(h.config(sub), h.DEFAULTS)
            os.makedirs(os.path.join(root, ".claude"))
            with open(os.path.join(root, ".claude", "ai-kit.json"), "w", encoding="utf-8") as f:
                json.dump({"main": "develop", "unknown": 1, "read_only": ["cpp/"]}, f)
            cfg = h.config(sub)
            self.assertEqual((cfg["main"], cfg["read_only"], "unknown" in cfg), ("develop", ["cpp/"], False))
            with open(os.path.join(root, ".claude", "ai-kit.json"), "w", encoding="utf-8") as f:
                f.write("[not an object")
            self.assertEqual(h.config(sub), h.DEFAULTS)


class HooksJson(unittest.TestCase):
    def test_every_registered_script_exists_and_runs_isolated(self):
        with open(os.path.join(HERE, "hooks.json"), encoding="utf-8") as f:
            hooks = json.load(f)["hooks"]
        scripts = set()
        for groups in hooks.values():
            for group in groups:
                for hook in group["hooks"]:
                    m = re.fullmatch(r'python3 -I "\$\{CLAUDE_PLUGIN_ROOT\}/hooks/(\w+\.py)"( --journal)?',
                                     hook["command"])
                    self.assertIsNotNone(m, hook["command"])
                    self.assertTrue(os.path.isfile(os.path.join(HERE, m.group(1))), m.group(1))
                    scripts.add(m.group(1))
        on_disk = {n for n in os.listdir(HERE) if n.endswith(".py") and not n.startswith(("test_", "_"))}
        self.assertEqual(scripts, on_disk)


if __name__ == "__main__":
    unittest.main(verbosity=1)
