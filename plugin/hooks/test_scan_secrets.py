"""Tests for scan_secrets.py. Run: python3 -B -I plugin/hooks/test_scan_secrets.py

Fake secrets are assembled at run time (prefix + filler) so this file holds no secret-shaped literal.
"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import scan_secrets as ss  # noqa: E402

A = "a1B2c3D4e5"  # filler


def fill(n, alphabet=A):
    return (alphabet * (n // len(alphabet) + 1))[:n]


FAKES = {
    "private key": "-----BEGIN " + "RSA PRIVATE KEY-----\nMIIE",
    "GitHub token": "token: " + "gh" + "p_" + fill(36),
    "fine-grained GitHub token": "github" + "_pat_" + fill(60),
    "API key": "key = " + "sk" + "-ant-" + fill(40),
    "AWS access key": "AK" + "IA" + fill(16, "ABCDEFGH23"),
    "AWS secret key": "aws_secret_" + "access_key = " + fill(40),
    "Slack token": "xo" + "xb-" + fill(20),
    "Google API key": "AI" + "za" + fill(35),
    "Azure DevOps PAT (new)": fill(76) + "AZ" + "DO" + fill(4),
    "Azure DevOps PAT (legacy)": "pat" + ": " + fill(52, "abcdefgh234567"),
    "OpenShift token": "sha256" + "~" + fill(43),
    "kubeconfig token": "users:\n- name: dev\n  user:\n    token" + ": " + fill(40),
    "npm auth token": "//pkgs.dev.azure.com/org/_packaging/feed/npm/registry/:_auth" + "Token=" + fill(40),
    "NuGet password": '<add key="ClearText' + 'Password" value="' + fill(20) + '" />',
    "connection-string password": "Server=db;Database=app;Pass" + "word=" + fill(14) + ";",
    "JSON secret": '{"client' + 'Secret": "' + fill(24) + '"}',
    "bearer": "Authorization: Bear" + "er " + fill(40),
    "env assignment": "API" + "_TOKEN=" + fill(24),
    "Splunk HEC token": "Authorization: Splu" + "nk " + "-".join(fill(n, "0123456789abcdef") for n in (8, 4, 4, 4, 12)),
    "Splunk observability token": "X-SF-" + "Token: " + fill(22),
    "splunk-rum CLI token": "splunk-rum sourcemaps upload --app-name web --tok" + "en " + fill(22),
    "HEC token in JSON": '{"hec' + 'Token": "' + fill(24) + '"}',
}

PLACEHOLDERS = [
    "Pass" + "word=<secret>;",
    "Pass" + "word=${DB_PASSWORD};",
    "Pass" + "word=$(DbPassword);",
    "Pass" + "word=%DB_PASSWORD%;",
    "Pass" + "word=***;",
    "Pass" + "word=;",
    '{"api' + 'Key": ""}',
    '{"api' + 'Key": "changeme"}',
    '{"to' + 'ken": "your-token-here"}',
    "API" + "_TOKEN=${{ secrets.API_TOKEN }}",
    "API" + "_TOKEN=$(System.AccessToken)",
    "//feed/:_auth" + "Token=${NPM_TOKEN}",
    '<add key="ClearText' + 'Password" value="%FEED_PAT%" />',
    "aws_secret_" + "access_key = <secret>",
    "token" + ": <redacted>",
    "splunk-rum sourcemaps upload --tok" + "en $(SPLUNK_ORG_TOKEN)",
    'splunk-rum sourcemaps upload --tok' + 'en "$SPLUNK_ORG_TOKEN"',
    "X-SF-" + "Token: ${SPLUNK_ACCESS_TOKEN}",
    "Authorization: Splu" + "nk <hec-token>",
]


class Find(unittest.TestCase):
    def test_each_real_looking_secret_is_found(self):
        for name, text in FAKES.items():
            self.assertIsNotNone(ss.find(text), name)

    def test_placeholders_pass(self):
        for text in PLACEHOLDERS:
            self.assertIsNone(ss.find(text), text)

    def test_ordinary_code_passes(self):
        for text in ("var token = await tokenService.GetAsync(ct);", "const password = form.value.password;",
                     "if (options.ApiKey is null) throw new InvalidOperationException();",
                     "readonly token = input.required<string>();", "PASSWORD_MIN_LENGTH = 12",
                     "rumAccessToken: environment.rum.token,", "SplunkRum.init({ realm: 'us1' });"):
            self.assertIsNone(ss.find(text), text)

    def test_reports_the_line_number(self):
        self.assertEqual(ss.find("line one\nline two\n" + FAKES["AWS access key"])[1], 3)

    def test_new_text_covers_every_edit_shape(self):
        ti = {"content": "a", "new_string": "b", "new_source": "c", "edits": [{"new_string": "d"}, "junk"]}
        self.assertEqual(ss.new_text(ti), "a\nb\nc\nd")


class Hook(unittest.TestCase):
    def run_hook(self, payload):
        return subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "scan_secrets.py")],
                              input=json.dumps(payload), capture_output=True, text=True, timeout=30)

    def test_claude_write_with_a_secret_is_blocked_without_echoing_it(self):
        value = fill(40)
        r = self.run_hook({"tool_name": "Write", "cwd": "/tmp",
                           "tool_input": {"file_path": "appsettings.json", "content": '{"to' + 'ken": "' + value + '"}'}})
        self.assertEqual(r.returncode, 2)
        self.assertIn("line 1", r.stderr)
        self.assertNotIn(value, r.stderr)

    def test_claude_multiedit_is_scanned(self):
        r = self.run_hook({"tool_name": "MultiEdit", "cwd": "/tmp",
                           "tool_input": {"file_path": "a.cs", "edits": [{"old_string": "x", "new_string": FAKES["Slack token"]}]}})
        self.assertEqual(r.returncode, 2)

    def test_copilot_apply_patch_scans_added_lines_only(self):
        removed = "*** Begin Patch\n*** Update File: .npmrc\n-" + FAKES["npm auth token"] + "\n+registry=x\n*** End Patch"
        self.assertEqual(self.run_hook({"toolName": "apply_patch", "cwd": "/tmp", "toolArgs": {"input": removed}}).returncode, 0)
        added = "*** Begin Patch\n*** Update File: .npmrc\n+" + FAKES["npm auth token"] + "\n*** End Patch"
        self.assertEqual(self.run_hook({"toolName": "apply_patch", "cwd": "/tmp", "toolArgs": {"input": added}}).returncode, 2)

    def test_clean_write_and_bash_pass(self):
        self.assertEqual(self.run_hook({"tool_name": "Write", "cwd": "/tmp",
                                        "tool_input": {"file_path": "a.cs", "content": "class A {}"}}).returncode, 0)
        self.assertEqual(self.run_hook({"tool_name": "Bash", "cwd": "/tmp",
                                        "tool_input": {"command": "echo " + FAKES["Slack token"]}}).returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
