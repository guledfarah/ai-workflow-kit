"""Tests for the plugin's bin/ tools. Run: python3 -B -I plugin/bin/tests/test_bin.py"""
import contextlib
import importlib.machinery
import importlib.util
import io
import json
import os
import subprocess
import sys
import tempfile
import unittest

BIN = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))


def load(name):
    loader = importlib.machinery.SourceFileLoader(name.replace("-", "_"), os.path.join(BIN, name))
    spec = importlib.util.spec_from_loader(loader.name, loader)
    module = importlib.util.module_from_spec(spec)
    loader.exec_module(module)
    return module


sibling = load("kit-sibling")
kit_test = load("kit-test")
check_slice = load("kit-check-slice")

SYSTEM_MAP = """# System map

| Repo | Kind | Host | Location | Default branch | Owner | Contracts |
|---|---|---|---|---|---|---|
| orders-api | api | github | acme/orders-api | main | Team A | OpenAPI: /openapi/v1.json |
| web-shell | angular-app | azdo | acme-org/Shop/web-shell | develop | Team B | — |
| broken | api | azdo | acme-org/only-two | main | Team C | — |
| evil | api | github | acme/x;rm -rf | main | Team C | — |
"""


def write(path, text):
    os.makedirs(os.path.dirname(path), exist_ok=True)
    with open(path, "w", encoding="utf-8") as f:
        f.write(text)


class Sibling(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        os.makedirs(os.path.join(self.root, ".git"))
        write(os.path.join(self.root, "docs", "architecture", "system-map.md"), SYSTEM_MAP)
        self.calls, self.replies = [], []
        self.old = (sibling.run_cli, os.getcwd(), os.environ.get("CLAUDE_PLUGIN_DATA"))
        sibling.run_cli = lambda cmd: (self.calls.append(cmd), self.replies.pop(0))[1]
        os.environ["CLAUDE_PLUGIN_DATA"] = os.path.join(self.root, "data")
        os.chdir(self.root)

    def tearDown(self):
        sibling.run_cli, cwd, data = self.old
        os.chdir(cwd)
        if data is None:
            os.environ.pop("CLAUDE_PLUGIN_DATA", None)
        else:
            os.environ["CLAUDE_PLUGIN_DATA"] = data
        self.tmp.cleanup()

    def run_main(self, *argv):
        out, err = io.StringIO(), io.StringIO()
        with contextlib.redirect_stderr(err):
            code = sibling.main(list(argv), out=out)
        return code, out.getvalue(), err.getvalue()

    def test_map_keeps_only_well_formed_rows(self):
        repos = sibling.load_map(self.root)
        self.assertEqual(sorted(repos), ["orders-api", "web-shell"])
        self.assertEqual(repos["web-shell"]["branch"], "develop")

    def test_unlisted_repo_is_refused_without_calling_a_cli(self):
        for name in ("payments-api", "evil", "broken"):
            code, _, err = self.run_main("read", name, "README.md")
            self.assertEqual(code, 1, name)
            self.assertIn("not in docs/architecture/system-map.md", err)
        self.assertEqual(self.calls, [])

    def test_dot_segments_and_bad_refs_are_refused(self):
        self.assertEqual(self.run_main("read", "orders-api", "../secrets.txt")[0], 1)
        self.assertEqual(self.run_main("read", "orders-api", "a.cs", "--ref", "x;y")[0], 1)
        self.assertEqual(self.calls, [])

    def test_github_read_and_tree_use_get(self):
        self.replies = [(0, "hello\n", ""), (0, json.dumps([{"type": "file", "name": "b.cs"},
                                                            {"type": "dir", "name": "src"}]), "")]
        self.assertEqual(self.run_main("read", "orders-api", "docs/a b.md"), (0, "hello\n", ""))
        self.assertEqual(self.run_main("tree", "ORDERS-API")[1], "src/\nb.cs\n")
        read, tree = self.calls
        self.assertEqual(read[:4], ["gh", "api", "--method", "GET"])
        self.assertEqual(read[4], "repos/acme/orders-api/contents/docs/a%20b.md?ref=main")
        self.assertIn("Accept: application/vnd.github.raw+json", read)
        self.assertEqual(tree[4], "repos/acme/orders-api/contents/?ref=main")

    def test_azdo_read_and_tree_use_get(self):
        self.replies = [(0, json.dumps({"path": "/src/a.ts", "content": "x = 1\n"}), ""),
                        (0, json.dumps({"value": [{"path": "/src", "isFolder": True},
                                                  {"path": "/src/app", "isFolder": True},
                                                  {"path": "/src/main.ts"}]}), "")]
        self.assertEqual(self.run_main("read", "web-shell", "src/a.ts", "--ref", "tags/v2")[1], "x = 1\n")
        self.assertEqual(self.run_main("tree", "web-shell", "src")[1], "app/\nmain.ts\n")
        read, tree = self.calls
        self.assertEqual(read[:5], ["az", "devops", "invoke", "--http-method", "GET"])
        for part in ("https://dev.azure.com/acme-org", "project=Shop", "repositoryId=web-shell", "path=/src/a.ts",
                     "versionDescriptor.versionType=tag", "versionDescriptor.version=v2", "includeContent=true"):
            self.assertIn(part, read)
        self.assertIn("recursionLevel=OneLevel", tree)
        self.assertIn("versionDescriptor.version=develop", tree)

    def test_cache_and_fresh(self):
        self.replies = [(0, "one", ""), (0, "two", "")]
        self.assertEqual(self.run_main("read", "orders-api", "a.md")[1], "one")
        self.assertEqual(self.run_main("read", "orders-api", "a.md")[1], "one")
        self.assertEqual(self.run_main("read", "orders-api", "a.md", "--fresh")[1], "two")
        self.assertEqual(len(self.calls), 2)

    def test_errors_map_to_exit_codes(self):
        self.replies = [(1, "", "gh: Not Found (HTTP 404)"), (1, "", "HTTP 401: Bad credentials")]
        self.assertEqual(self.run_main("read", "orders-api", "x.md")[0], 1)
        code, _, err = self.run_main("read", "orders-api", "y.md")
        self.assertEqual(code, 3)
        self.assertIn("never signs in for you", err)

    def test_usage_and_list(self):
        self.assertEqual(self.run_main("push", "orders-api")[0], 2)
        self.assertEqual(self.run_main("read", "orders-api")[0], 2)
        self.assertEqual(self.run_main("list")[1].splitlines()[0], "orders-api\tgithub\tacme/orders-api\tmain")

    def test_missing_map_refuses(self):
        os.remove(os.path.join(self.root, "docs", "architecture", "system-map.md"))
        self.assertEqual(self.run_main("list")[0], 1)


class KitTest(unittest.TestCase):
    def test_parse_args(self):
        opts = kit_test.parse_args(["dotnet", "MyApp.Api.Tests", "--", "--filter-class", "*OrderTests"])
        self.assertEqual((opts["kind"], opts["names"], opts["extra"]),
                         ("dotnet", ["MyApp.Api.Tests"], ["--filter-class", "*OrderTests"]))
        self.assertEqual(kit_test.parse_args([])["kind"], "all")
        self.assertEqual(kit_test.parse_args(["web", "--hang-timeout", "30"])["hang"], 30.0)
        for bad in (["Api"], ["--watch"], ["web", "--hang-timeout"]):
            with self.assertRaises(ValueError):
                kit_test.parse_args(bad)

    def test_sensitive_variables_are_removed(self):
        env = {"PATH": "/bin", "HOME": "/h", "ConnectionStrings__Db": "x", "AWS_ACCESS_KEY_ID": "x",
               "SYSTEM_ACCESSTOKEN": "x", "Db2Password": "x", "AZURE_DEVOPS_EXT_PAT": "x", "PATTERN": "keep",
               "MyApp__ApiKey": "x", "NPM_CONFIG_CREDENTIALS": "x"}
        self.assertEqual(sorted(kit_test.test_env(env)), ["HOME", "PATH", "PATTERN"])

    def test_discovery_and_pick(self):
        with tempfile.TemporaryDirectory() as tmp:
            for rel in ("tests/MyApp.Api.Tests/MyApp.Api.Tests.csproj", "tests/MyApp.Domain.Tests/MyApp.Domain."
                        "Tests.csproj", "src/MyApp.Api/bin/Copy.Tests.csproj"):
                write(os.path.join(tmp, rel), "<Project/>")
            write(os.path.join(tmp, "web", "shop", "package.json"), json.dumps({"scripts": {"test": "ng test"}}))
            write(os.path.join(tmp, "web", "shop", "node_modules", "x", "package.json"),
                  json.dumps({"scripts": {"test": "x"}}))
            write(os.path.join(tmp, "tools", "package.json"), json.dumps({"scripts": {"build": "x"}}))
            projects = kit_test.dotnet_projects(tmp)
            self.assertEqual([os.path.basename(p) for p in projects],
                             ["MyApp.Api.Tests.csproj", "MyApp.Domain.Tests.csproj"])
            self.assertEqual(kit_test.web_projects(tmp), [os.path.join(tmp, "web", "shop")])
            self.assertEqual(kit_test.pick(projects, ["api"], "project"), projects[:1])
            with self.assertRaises(ValueError):
                kit_test.pick(projects, ["MyApp"], "project")

    def test_commands_never_watch(self):
        with tempfile.TemporaryDirectory() as tmp:
            self.assertEqual(kit_test.web_command(tmp, []), ["npm", "test", "--", "--watch=false"])
            write(os.path.join(tmp, "pnpm-lock.yaml"), "")
            self.assertEqual(kit_test.web_command(tmp, ["--x"]), ["pnpm", "test", "--watch=false", "--x"])
            self.assertIn("--logger", kit_test.dotnet_command("a.csproj", tmp, []))
            write(os.path.join(tmp, "global.json"), json.dumps({"test": {"runner": "Microsoft.Testing.Platform"}}))
            self.assertEqual(kit_test.dotnet_command("a.csproj", tmp, [])[2:4], ["--project", "a.csproj"])

    def test_lock_is_exclusive_and_stale_locks_are_taken(self):
        with tempfile.TemporaryDirectory() as tmp:
            lock = os.path.join(tmp, "lock")
            self.assertTrue(kit_test.take_lock(lock))
            self.assertFalse(kit_test.take_lock(lock))
            kit_test.release_lock(lock)
            write(lock, "999999999")
            self.assertTrue(kit_test.take_lock(lock))
            kit_test.release_lock(lock)
            self.assertFalse(os.path.exists(lock))

    def test_run_one_reports_failures_and_hangs(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = io.StringIO()
            code = kit_test.run_one("x", [sys.executable, "-c", "print('  Failed Orders.Rejects [3 ms]')"],
                                    tmp, dict(os.environ), os.path.join(tmp, "x.log"), 30, out)
            self.assertEqual(code, 0)
            self.assertIn("FAIL Failed Orders.Rejects", out.getvalue())
            out = io.StringIO()
            code = kit_test.run_one("h", [sys.executable, "-c", "import time; print('start', flush=True); "
                                          "time.sleep(30)"], tmp, dict(os.environ), os.path.join(tmp, "h.log"),
                                    1, out)
            self.assertIsNone(code)
            self.assertIn("HANG h", out.getvalue())
            self.assertIn("  start", out.getvalue())


class CheckSlice(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        self.origin = os.path.join(self.root, "origin.git")
        self.repo = os.path.join(self.root, "repo")
        self.git("init", "-q", "--bare", "-b", "main", self.origin, cwd=self.root)
        self.git("clone", "-q", self.origin, self.repo, cwd=self.root)
        write(os.path.join(self.repo, "CHANGELOG.md"), "# Changelog\n")
        write(os.path.join(self.repo, "docs", "roadmap.md"), "**Current phase:** 1\n")
        write(os.path.join(self.repo, "docs", "specs", "040-orders", "spec.md"), "AC-040-01 and AC-040-02\n")
        self.git("add", "-A")
        self.git("-c", "user.name=t", "-c", "user.email=t@example.com", "commit", "-q", "-m", "init")
        self.git("push", "-q", "origin", "HEAD:main")
        self.git("checkout", "-q", "-b", "feature")
        self.old = os.getcwd()
        os.chdir(os.path.join(self.repo, "docs"))

    def tearDown(self):
        os.chdir(self.old)
        self.tmp.cleanup()

    def git(self, *args, cwd=None):
        subprocess.run(["git", *args], cwd=cwd or self.repo, check=True, capture_output=True)

    def run_main(self, *argv):
        out = io.StringIO()
        with contextlib.redirect_stdout(out), contextlib.redirect_stderr(io.StringIO()):
            code = check_slice.main(list(argv))
        return code, out.getvalue()

    def test_spec_slice_reports_what_is_missing_then_passes(self):
        code, out = self.run_main("040", "01", "AC-040-03")
        self.assertEqual(code, 1)
        for line in ("AC-040-01: no test tagged", "AC-040-03: not in docs/specs/040-orders/spec.md",
                     "CHANGELOG.md: not changed", "docs/roadmap.md: not changed",
                     "docs/specs/040-orders/spec.md: not changed"):
            self.assertIn(line, out)
        write(os.path.join(self.repo, "tests", "OrderTests.cs"), '[Trait("AC", "AC-040-01")]\n')
        write(os.path.join(self.repo, "web", "orders.spec.ts"), "it('AC-040-02 shows the total', () => {});\n")
        for doc in ("CHANGELOG.md", "docs/roadmap.md", "docs/specs/040-orders/spec.md"):
            with open(os.path.join(self.repo, doc), "a", encoding="utf-8") as f:
                f.write("changed\n")
        code, out = self.run_main("040", "01", "02")
        self.assertEqual(code, 0, out)
        self.assertIn("OK nothing missing", out)

    def test_card_slice_needs_tests_and_changelog_only(self):
        write(os.path.join(self.repo, "web", "cart.spec.ts"), "test(`AB1234-01 adds an item`, () => {});\n")
        code, out = self.run_main("AB1234", "01", "02")
        self.assertEqual(code, 1)
        self.assertNotIn("AB1234-01", out.split("MISSING", 1)[1])
        self.assertIn("AB1234-02: no test tagged", out)
        self.assertIn("CHANGELOG.md: not changed", out)
        self.assertNotIn("roadmap", out)
        self.assertIn("commit or PR; not checked", out)

    def test_usage(self):
        self.assertEqual(self.run_main("040")[0], 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
