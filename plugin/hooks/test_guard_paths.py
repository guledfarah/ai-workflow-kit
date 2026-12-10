"""Tests for guard_paths.py. Run: python3 -B -I plugin/hooks/test_guard_paths.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import _hookio  # noqa: E402
import guard_paths as gp  # noqa: E402

CFG = dict(_hookio.DEFAULTS)


class Paths(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)

    def tearDown(self):
        self.tmp.cleanup()

    def why(self, path, cfg=CFG):
        return gp.problem(path, self.root, cfg)

    def test_ordinary_source_files_are_allowed(self):
        for path in ("src/MyApp.Api/Program.cs", "web/src/app/app.component.ts", "infra/main.tf",
                     "infra/env/dev.example.tfvars", ".env.example", ".env.template", "docs/legacy/README.md",
                     "deploy/base/deployment.yaml", "src/MyApp.Api/bin.cs", "web/src/app/objects.ts"):
            self.assertIsNone(self.why(path), path)

    def test_read_only_legacy_folder_is_blocked_relative_and_absolute(self):
        self.assertIn("read-only", self.why("legacy/src/orders.cpp"))
        self.assertIn("read-only", self.why(os.path.join(self.root, "legacy", "orders.h")))

    def test_read_only_folders_come_from_config(self):
        cfg = dict(CFG, read_only=["vendor/cpp/"])
        self.assertIsNone(self.why("legacy/x.cpp", cfg))
        self.assertIn("read-only", self.why("vendor/cpp/a.cpp", cfg))

    def test_read_only_does_not_match_a_sibling_prefix(self):
        self.assertIsNone(self.why("legacy-notes/a.md"))

    def test_dotdot_cannot_escape_into_read_only(self):
        self.assertIn("read-only", self.why("src/../legacy/a.cpp"))

    def test_terraform_state_and_real_tfvars_are_blocked(self):
        for path in ("infra/terraform.tfstate", "infra/terraform.tfstate.backup", "infra/.terraform/providers/x",
                     "infra/env/prod.tfvars", "infra/prod.tfvars.json"):
            self.assertIsNotNone(self.why(path), path)

    def test_credential_files_are_blocked(self):
        for path in ("deploy/kubeconfig", "deploy/dev.kubeconfig", ".kube/config", ".aws/credentials",
                     ".ssh/id_rsa", "certs/api.pfx", "certs/api.p12", "keys/app.jks", "keys/app.keystore",
                     ".env", ".env.local", "web/.env.production"):
            self.assertIsNotNone(self.why(path), path)

    def test_generated_output_is_blocked(self):
        for path in ("web/node_modules/x/index.js", "src/MyApp.Api/obj/project.assets.json",
                     "src/MyApp.Api/bin/Debug/net10.0/x.dll", "web/.angular/cache/x"):
            self.assertIn("generated", self.why(path), path)


class Hook(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = self.tmp.name
        os.mkdir(os.path.join(self.root, ".git"))

    def tearDown(self):
        self.tmp.cleanup()

    def run_hook(self, payload):
        return subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "guard_paths.py")],
                              input=json.dumps(payload), capture_output=True, text=True, timeout=30)

    def test_claude_write_to_legacy_exits_2(self):
        r = self.run_hook({"tool_name": "Write", "cwd": self.root,
                           "tool_input": {"file_path": "legacy/a.cpp", "content": "x"}})
        self.assertEqual(r.returncode, 2)
        self.assertIn("guard-paths", r.stderr)

    def test_copilot_create_file_is_normalised(self):
        r = self.run_hook({"toolName": "create_file", "cwd": self.root,
                           "toolArgs": json.dumps({"filePath": "infra/prod.tfvars", "content": "x"})})
        self.assertEqual(r.returncode, 2)

    def test_copilot_apply_patch_checks_every_file(self):
        patch = "*** Begin Patch\n*** Update File: src/a.cs\n+x\n*** Add File: .env\n+y\n*** End Patch"
        r = self.run_hook({"toolName": "apply_patch", "cwd": self.root, "toolArgs": {"input": patch}})
        self.assertEqual(r.returncode, 2)

    def test_allowed_write_and_other_tools_pass(self):
        ok = self.run_hook({"tool_name": "Edit", "cwd": self.root,
                            "tool_input": {"file_path": "src/a.cs", "old_string": "a", "new_string": "b"}})
        self.assertEqual((ok.returncode, ok.stdout), (0, ""))
        bash = self.run_hook({"tool_name": "Bash", "cwd": self.root, "tool_input": {"command": "cat .env"}})
        self.assertEqual(bash.returncode, 0)

    def test_config_file_sets_read_only(self):
        os.mkdir(os.path.join(self.root, ".claude"))
        with open(os.path.join(self.root, ".claude", "ai-kit.json"), "w", encoding="utf-8") as f:
            json.dump({"read_only": ["cpp/"]}, f)
        r = self.run_hook({"tool_name": "Write", "cwd": self.root,
                           "tool_input": {"file_path": "cpp/main.cpp", "content": "x"}})
        self.assertEqual(r.returncode, 2)


if __name__ == "__main__":
    unittest.main(verbosity=1)
