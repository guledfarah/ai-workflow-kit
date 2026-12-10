"""Tests for guard_tests.py. Run: python3 -B -I plugin/hooks/test_guard_tests.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _hookio  # noqa: E402
import guard_tests as gt  # noqa: E402

DENIED = [
    "dotnet test", "dotnet test MyApp.slnx --filter-trait AC=AB1234-01", "cd src && dotnet test",
    "dotnet run --project tests/MyApp.Api.Tests", "dotnet tests/MyApp.Api.Tests/bin/Debug/net10.0/MyApp.Api.Tests.dll",
    "./tests/MyApp.Api.Tests/bin/Debug/net10.0/MyApp.Api.Tests", "env -u GITHUB_TOKEN dotnet test",
    "timeout 600 dotnet test", "CI=true npm test", "npm test", "npm t", "npm run test", "npm run test:ci",
    "npm --prefix web run test", "pnpm test", "pnpm run test-unit", "yarn test", "yarn vitest run", "bun test",
    "ng test", "ng test --watch=false", "npx ng test", "npx vitest run", "npx jest", "npx karma start",
    "pnpm exec vitest", "pnpm dlx jest", "vitest", "vitest run", "jest --ci", "karma start karma.conf.js",
    "nx test web", "npx nx run web:test", "nx run-many -t test", "nx affected --targets=lint,test", "nx web:test",
    "bash -c 'cd web && npm test'", "pwsh -Command 'npm test'", "eval 'dotnet test'", "ls; npm test",
]

ALLOWED = [
    "kit-test all", "kit-test dotnet MyApp.Api.Tests -- --filter-class '*Order*'", "kit-test web",
    "dotnet build", "dotnet test --help", "dotnet test --list-tests", "dotnet run --project src/MyApp.Api",
    "dotnet format --verify-no-changes", "npm ci", "npm run build", "npm run lint", "npm run e2e",
    "npx playwright test", "ng build", "ng lint", "nx build web", "nx run-many -t lint,build", "vitest list",
    "jest --listTests", "npx jest --help", "git status", "grep -r 'npm test' docs", "echo dotnet test",
]


class Bash(unittest.TestCase):
    def test_test_runs_outside_kit_test_are_denied(self):
        for command in DENIED:
            self.assertTrue(gt.runs_in(command), command)

    def test_kit_test_listing_and_other_commands_pass(self):
        for command in ALLOWED:
            self.assertFalse(gt.runs_in(command), command)

    def test_unbalanced_quotes_ask_only_when_tests_may_run(self):
        self.assertIsNone(gt.runs_in("npm test -- -t 'x"))
        self.assertFalse(gt.runs_in("echo 'hello"))


def event(tool, cwd, **ti):
    return _hookio.Event(tool, [ti], cwd, "claude", "PreToolUse")


class Skips(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def decide(self, tool, **ti):
        return gt.decide(event(tool, self.cwd, **ti))

    def test_csharp_skips_ask(self):
        for new in ('[Fact(Skip = "flaky")]', "[Fact(Explicit = true)]", 'Assert.Skip("x");', "[Ignore]",
                    '[Test, Ignore("x")]', 'Assert.Inconclusive("x");', 'Assert.SkipWhen(true, "x");'):
            got = self.decide("Edit", file_path="tests/MyApp.Api.Tests/OrderTests.cs", old_string="[Fact]",
                              new_string=new)
            self.assertEqual(got and got[0], "ask", new)

    def test_csharp_test_folders_are_recognised(self):
        for path in ("tests/A.cs", "src/MyApp.Api.Tests/A.cs", "test/MyApp.Tests.Integration/A.cs",
                     "MyAppTests/A.cs"):
            self.assertTrue(gt.adds_skip(event("Edit", self.cwd), {"file_path": path, "new_string": "[Ignore]"}),
                            path)
        self.assertFalse(gt.adds_skip(event("Edit", self.cwd), {"file_path": "src/MyApp.Api/A.cs",
                                                                "new_string": "Skip = 3;"}))

    def test_typescript_skips_and_focus_ask(self):
        for new in ("it.skip('x', () => {})", "describe.only('x', () => {})", "xit('x', () => {})",
                    "fdescribe('x', () => {})", "test.fixme('x', async () => {})", "test.describe.skip('x', () => {})"):
            got = self.decide("Edit", file_path="web/src/app/orders/orders.component.spec.ts", old_string="",
                              new_string=new)
            self.assertEqual(got and got[0], "ask", new)

    def test_existing_skips_and_non_test_files_pass(self):
        self.assertIsNone(self.decide("Edit", file_path="web/a.spec.ts", old_string="it.skip('a', f)",
                                      new_string="it.skip('a', g)"))
        self.assertIsNone(self.decide("Edit", file_path="web/src/app/a.ts", old_string="", new_string="it.only(x)"))
        self.assertIsNone(self.decide("Edit", file_path="web/a.spec.ts", old_string="", new_string="it('fits', f)"))

    def test_write_compares_with_the_file_on_disk(self):
        os.makedirs(os.path.join(self.cwd, "tests"))
        with open(os.path.join(self.cwd, "tests", "A.cs"), "w", encoding="utf-8") as f:
            f.write('[Fact(Skip = "old")]')
        self.assertIsNone(self.decide("Write", file_path="tests/A.cs", content='[Fact(Skip = "old")] // more'))
        self.assertEqual(self.decide("Write", file_path="tests/B.cs", content='[Fact(Skip = "new")]')[0], "ask")

    def test_multiedit(self):
        got = self.decide("MultiEdit", file_path="tests/A.cs", edits=[{"old_string": "a", "new_string": "[Ignore]"}])
        self.assertEqual(got[0], "ask")


class Hook(unittest.TestCase):
    def run_hook(self, payload):
        r = subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "guard_tests.py")],
                           input=json.dumps(payload), capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else None

    def test_claude_format_denies(self):
        out = self.run_hook({"tool_name": "Bash", "cwd": "/tmp", "tool_input": {"command": "ng test"}})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertIn("kit-test", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_copilot_format_denies(self):
        out = self.run_hook({"toolName": "run_in_terminal", "cwd": "/tmp", "toolArgs": {"command": "dotnet test"}})
        self.assertEqual(out["permissionDecision"], "deny")

    def test_copilot_patch_adding_focus_asks(self):
        patch = "*** Begin Patch\n*** Update File: web/a.spec.ts\n+fit('x', () => {});\n*** End Patch"
        out = self.run_hook({"toolName": "apply_patch", "cwd": "/tmp", "toolArgs": {"input": patch}})
        self.assertEqual(out["permissionDecision"], "ask")

    def test_allowed_command_prints_nothing(self):
        self.assertIsNone(self.run_hook({"tool_name": "Bash", "cwd": "/tmp", "tool_input": {"command": "kit-test"}}))


if __name__ == "__main__":
    unittest.main(verbosity=1)
