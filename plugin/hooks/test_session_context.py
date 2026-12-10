"""Tests for session_context.py. Run: python3 -B -I plugin/hooks/test_session_context.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import session_context as sc  # noqa: E402


def write(root, rel, text):
    path = os.path.join(root, rel)
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class Snapshot(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        os.makedirs(os.path.join(self.root, ".git"))

    def tearDown(self):
        self.tmp.cleanup()

    def test_silent_without_a_roadmap(self):
        self.assertIsNone(sc.snapshot(self.root, {}))

    def test_phase_specs_adrs_and_legacy(self):
        write(self.root, "docs/roadmap.md", "# Roadmap\n\n**Current phase:** 2 — Orders API\n")
        write(self.root, "docs/specs/010-orders/spec.md", "# Orders\n- **Status:** Approved\n")
        write(self.root, "docs/specs/020-returns/spec.md", "# Returns\n- **Status:** Draft\n")
        write(self.root, "docs/specs/030-refunds/spec.md", "# Refunds\n- **Status:** Approved\n")
        write(self.root, "docs/adr/0000-template.md", "- **Status:** Proposed\n")
        write(self.root, "docs/adr/0004-kafka-outbox.md", "# Outbox\n- **Status:** Proposed\n")
        write(self.root, "docs/adr/0005-dynamo.md", "- **Status:** Accepted\n")
        os.makedirs(os.path.join(self.root, "legacy"))
        text = sc.snapshot(self.root, {})
        self.assertIn("Roadmap phase: 2 — Orders API", text)
        self.assertIn("Specs by status: Approved 2, Draft 1", text)
        self.assertIn("Proposed ADRs awaiting decision: 0004", text)
        self.assertNotIn("0000", text)
        self.assertIn("Legacy (read-only, never edit): legacy/", text)
        self.assertLessEqual(len(text.splitlines()), 12)

    def test_legacy_line_only_when_relevant(self):
        write(self.root, "docs/roadmap.md", "**Current phase:** 1\n")
        self.assertNotIn("Legacy", sc.snapshot(self.root, {}))
        os.makedirs(os.path.join(self.root, "docs", "legacy"))
        self.assertIn("work from docs/legacy/", sc.snapshot(self.root, {}))

    def test_secret_names_are_listed_without_values(self):
        write(self.root, "docs/roadmap.md", "**Current phase:** 1\n")
        value = "pa" + "ss-" + "9f8e7d6c5b"
        env = {"ConnectionStrings__Orders": value, "Kafka__Sasl__" + "Pass" + "word": value,
               "Auth__ClientSecret": value, "Empty__ApiKey": "", "HOME": "/home/u", "Logging__LogLevel": "Debug"}
        text = sc.snapshot(self.root, env)
        self.assertIn("ConnectionStrings__Orders", text)
        self.assertIn("Auth__ClientSecret", text)
        self.assertIn("Kafka__Sasl__", text)
        self.assertNotIn("Empty__ApiKey", text)
        self.assertNotIn("Logging__LogLevel", text)
        self.assertNotIn(value, text)


class Hook(unittest.TestCase):
    def test_prints_session_context_json_or_nothing(self):
        with tempfile.TemporaryDirectory() as root:
            os.makedirs(os.path.join(root, ".git"))
            run = [sys.executable, "-B", "-I", os.path.join(HERE, "session_context.py")]
            payload = json.dumps({"hook_event_name": "SessionStart", "cwd": root, "source": "startup"})
            r = subprocess.run(run, input=payload, capture_output=True, text=True, timeout=30)
            self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)
            write(root, "docs/roadmap.md", "**Current phase:** 3 — Cutover\n")
            r = subprocess.run(run, input=payload, capture_output=True, text=True, timeout=30)
            out = json.loads(r.stdout)["hookSpecificOutput"]
            self.assertEqual(out["hookEventName"], "SessionStart")
            self.assertIn("3 — Cutover", out["additionalContext"])

    def test_bad_input_never_fails(self):
        r = subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "session_context.py")], input="not json",
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
