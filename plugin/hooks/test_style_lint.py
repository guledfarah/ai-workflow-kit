"""Tests for style_lint.py. Run: python3 -B -I plugin/hooks/test_style_lint.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import style_lint as sl  # noqa: E402

ANGULAR = {"dependencies": {"@angular/core": "^22.0.0", "@ngrx/store": "^22.0.0"}}
ANGULAR_I18N = {"dependencies": {"@angular/core": "^22.0.0", "@angular/localize": "^22.0.0"}}


def rules(findings):
    return [(line, rule) for _, line, rule, _ in findings]


class Styles(unittest.TestCase):
    def test_raw_values_are_flagged(self):
        scss = "\n".join([
            ".card {",
            "  color: #1a2b3c;",                       # 2 hex
            "  background: rgba(0, 0, 0, 0.5);",       # 3 raw colour
            "  padding: 16px;",                        # 4 px
            "  margin-left: var(--space-2);",          # 5 physical
            "  border: 1px solid var(--border);",      # fine: hairline
            "  gap: var(--space-3);",                  # fine
            "}",
            ":host ::ng-deep .mat-mdc-button { }",     # 9 ng-deep
            "@media (min-width: 768px) { }",           # fine: breakpoint
            "  --brand: #0055aa;",                     # fine: token definition
            "  color: #fff; // style-lint-ignore",     # ignored
            "  text-align: left;",                     # 13 physical
            "/* color: #000; padding: 8px; */",        # fine: comment
        ])
        self.assertEqual(rules(sl.lint_styles("a.scss", scss)),
                         [(2, "hex-colour"), (3, "raw-colour"), (4, "px-value"), (5, "physical-dir"), (9, "ng-deep"),
                          (13, "physical-dir")])

    def test_rules_can_be_disabled_per_file(self):
        self.assertEqual(sl.lint_styles("a.scss", "/* style-lint-disable px-value */\na { width: 320px; }"), [])


class Templates(unittest.TestCase):
    def test_hard_coded_text_is_flagged(self):
        html = "\n".join([
            "<h1>Orders</h1>",                                            # 1
            "<h2 i18n>Recent orders</h2>",                                # fine
            "<p>{{ 'orders.empty' | transloco }}</p>",                    # fine
            "<input placeholder=\"Search orders\" />",                    # 4
            "<input placeholder=\"Search\" i18n-placeholder />",          # fine
            "<input [placeholder]=\"label()\" />",                        # fine
            "@if (orders().length === 0) {",                              # fine: control flow
            "  <span translate>orders.none</span>",                       # fine
            "} @else {",
            "  <button type=\"submit\">",
            "    Save changes",                                           # 11
            "  </button>",
            "}",
            "<div style=\"color: red\">&nbsp;</div>",                     # 14 inline style
            "<!-- <p>Commented out</p> -->",                              # fine
            "<td>{{ order.total | currency }}</td>",                      # fine
        ])
        self.assertEqual(rules(sl.lint_template("a.html", html)),
                         [(1, "hardcoded-text"), (4, "hardcoded-text"), (11, "hardcoded-text"), (14, "inline-style")])


class Adoption(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.root = os.path.realpath(self.tmp.name)
        os.makedirs(os.path.join(self.root, ".git"))

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rel, text):
        path = os.path.join(self.root, rel)
        os.makedirs(os.path.dirname(path), exist_ok=True)
        with open(path, "w", encoding="utf-8") as f:
            f.write(text if isinstance(text, str) else json.dumps(text))
        return path

    def test_rules_switch_on_only_when_adopted(self):
        self.write("web/package.json", ANGULAR)
        scss = self.write("web/src/app/a.component.scss", "a { color: #123456; }")
        html = self.write("web/src/app/a.component.html", "<p>Hello there</p>")
        self.assertEqual(sl.lint(scss, self.root, {}), [])
        self.assertEqual(sl.lint(html, self.root, {}), [])
        self.write("web/src/styles/_tokens.scss", ":root {\n  --brand: #123456;\n}")
        self.write("web/package.json", ANGULAR_I18N)
        self.assertEqual(rules(sl.lint(scss, self.root, {})), [(1, "hex-colour")])
        self.assertEqual(rules(sl.lint(html, self.root, {})), [(1, "hardcoded-text")])
        self.assertEqual(sl.lint(os.path.join(self.root, "web/src/styles/_tokens.scss"), self.root, {}), [])

    def test_non_angular_projects_are_ignored(self):
        self.write("site/package.json", {"dependencies": {"react": "^19.0.0"}})
        self.write("site/src/tokens.css", ":root { --x: #000; }")
        self.assertEqual(sl.lint(self.write("site/src/a.css", "a { color: #fff; }"), self.root, {}), [])

    def test_hook_reports_on_stderr_with_exit_2(self):
        self.write("web/package.json", ANGULAR_I18N)
        self.write("web/src/app/a.component.html", "<p>Hello there</p>")
        for payload in ({"tool_name": "Write", "cwd": self.root,
                         "tool_input": {"file_path": "web/src/app/a.component.html"}},
                        {"toolName": "create_file", "cwd": self.root,
                         "toolArgs": {"filePath": os.path.join(self.root, "web/src/app/a.component.html")}}):
            r = subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "style_lint.py")],
                               input=json.dumps(payload), capture_output=True, text=True, timeout=30)
            self.assertEqual(r.returncode, 2, r.stderr)
            self.assertIn("web/src/app/a.component.html:1 [hardcoded-text]", r.stderr)

    def test_hook_is_silent_for_clean_or_other_files(self):
        for payload in ("not json", json.dumps({"tool_name": "Write", "cwd": self.root,
                                                "tool_input": {"file_path": "README.md"}})):
            r = subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "style_lint.py")], input=payload,
                               capture_output=True, text=True, timeout=30)
            self.assertEqual((r.returncode, r.stdout, r.stderr), (0, "", ""))

    def test_cli_all(self):
        self.write("web/package.json", ANGULAR_I18N)
        self.write("web/src/app/a.component.html", "<p>Hello there</p>")
        self.write("web/node_modules/x/b.html", "<p>Vendor text</p>")
        r = subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "style_lint.py"), "--all"],
                           cwd=self.root, capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 1, r.stdout + r.stderr)
        self.assertIn("1 issue(s)", r.stdout)


if __name__ == "__main__":
    unittest.main(verbosity=1)
