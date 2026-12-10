#!/usr/bin/env python3
"""Angular style lint: design tokens in component styles, translated text in templates.

  Hook mode (PostToolUse on Edit/Write/MultiEdit, event on stdin): lints the changed file; exit 2 sends the findings to
  the agent so it fixes them now. Silent otherwise.
  CLI mode: style_lint.py <file>...  or  style_lint.py --all  (every Angular project in the repo); exit 1 on findings.

Each rule set switches itself on only when the project has adopted the practice, so a repo is never nagged about
something it hasn't chosen:
  - styles (*.scss, *.css under an Angular project), when the project defines CSS custom properties (`--name:`):
      hex-colour   #fff / #ffaa00 outside a custom-property definition   raw-colour  rgb()/hsl()/oklch() literals
      px-value     px sizes above 2px (use a spacing or size token, or rem; media queries are exempt)
      physical-dir margin-left, padding-right, left:, text-align: left, … (use logical properties)
      ng-deep      ::ng-deep (deprecated; style the child through its inputs or a custom property)
  - templates (*.html under an Angular project except index.html), when it uses @angular/localize, Transloco or
    ngx-translate:
      hardcoded-text  literal text nodes and placeholder/title/alt/aria-label values without i18n / translate
      inline-style    static style="…" attributes
A line containing "style-lint-ignore" is skipped; "style-lint-disable <rule>" anywhere in a file turns that rule off
for the file (say why in the PR). Design-definition files (a name containing tokens, theme, palette or variables) are
exempt from the style rules.
"""
import glob
import json
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _hookio  # noqa: E402

I18N_PACKAGES = ("@angular/localize", "@jsverse/transloco", "@ngneat/transloco", "@ngx-translate/core")
DESIGN_FILE = re.compile(r"(?i)(?:tokens?|theme|palette|variables)[^/\\]*\.s?css$")
CUSTOM_PROPERTY = re.compile(r"^\s*--[\w-]+\s*:", re.MULTILINE)
HEX = re.compile(r"#(?:[0-9a-fA-F]{8}|[0-9a-fA-F]{6}|[0-9a-fA-F]{3,4})\b")
RAW_COLOUR = re.compile(r"\b(?:rgba?|hsla?|hwb|oklch|oklab|lab|lch|color)\(")
PX = re.compile(r"(?<![\w.-])(\d*\.?\d+)px\b")
PHYSICAL = re.compile(r"\b(?:margin|padding|border)-(?:left|right)\b|(?:^|[\s;{])(?:left|right)\s*:"
                      r"|text-align\s*:\s*(?:left|right)|float\s*:\s*(?:left|right)"
                      r"|border-(?:top|bottom)-(?:left|right)-radius")
TEXT_ATTR = re.compile(r"(?<![\w\[\(.*-])(placeholder|title|alt|aria-label|label)\s*=\s*\"([^\"]*)\"")
STATIC_STYLE = re.compile(r"(?<![\w\[.-])style\s*=\s*\"")
CONTROL_FLOW = re.compile(r"@(?:if|else\s+if|else|for|switch|case|default|defer|placeholder|loading|error|empty)\b"
                          r"\s*(?:\((?:[^()]|\([^()]*\))*\))?\s*\{|@let\s[^;]*;|[{}]")
TRANSLATED = re.compile(r"\s(?:i18n(?:-[\w-]+)?|translate|transloco)(?:[\s=>/]|$)")
WORD = re.compile(r"[A-Za-z]{2,}")
SKIP_DIRS = {"node_modules", "dist", ".angular", "coverage"}


def read(path):
    try:
        with open(path, encoding="utf-8") as f:
            return f.read()
    except (OSError, UnicodeDecodeError):
        return None


def angular_project(path, root):
    """(folder, dependencies) of the nearest package.json inside root, when it depends on @angular/core."""
    folder = os.path.dirname(path)
    while folder.startswith(root):
        text = read(os.path.join(folder, "package.json"))
        if text is not None:
            try:
                data = json.loads(text)
            except ValueError:
                return None, None
            deps = {**(data.get("dependencies") or {}), **(data.get("devDependencies") or {}),
                    **(data.get("peerDependencies") or {})}
            return (folder, deps) if "@angular/core" in deps else (None, None)
        if folder == root:
            break
        folder = os.path.dirname(folder)
    return None, None


def source_files(project, *exts):
    for path in glob.glob(os.path.join(project, "**", "*"), recursive=True):
        parts = set(os.path.relpath(path, project).replace("\\", "/").split("/"))
        if path.endswith(exts) and not parts & SKIP_DIRS:
            yield path


def uses_tokens(project):
    return any(CUSTOM_PROPERTY.search(read(p) or "") for p in source_files(project, ".scss", ".css"))


def keep(findings, text):
    """Drops findings on lines marked style-lint-ignore and rules disabled in the file."""
    disabled = set(re.findall(r"style-lint-disable\s+([\w-]+)", text))
    ignored = {n for n, line in enumerate(text.split("\n"), 1) if "style-lint-ignore" in line}
    return sorted(f for f in findings if f[2] not in disabled and f[1] not in ignored)


def lint_styles(rel, text):
    body = re.sub(r"/\*.*?\*/", lambda m: re.sub(r"[^\n]", " ", m.group(0)), text, flags=re.S)
    findings = []
    for i, line in enumerate(body.split("\n"), 1):
        code = re.sub(r"(?<!:)//.*", "", line)
        if CUSTOM_PROPERTY.match(code):
            continue
        if HEX.search(code):
            findings.append((rel, i, "hex-colour", "use var(--token) instead of a hex colour"))
        if RAW_COLOUR.search(code) and "var(" not in code:
            findings.append((rel, i, "raw-colour", "use var(--token) instead of a literal colour"))
        if not re.match(r"\s*@(?:media|include|container)\b", code) and any(float(m.group(1)) > 2
                                                                           for m in PX.finditer(code)):
            findings.append((rel, i, "px-value", "use a spacing or size token (var(--space-…)) or rem, not px"))
        if PHYSICAL.search(code):
            findings.append((rel, i, "physical-dir",
                             "use logical properties (margin-inline-start, inset-inline-end, text-align: start, …)"))
        if "::ng-deep" in code:
            findings.append((rel, i, "ng-deep",
                             "::ng-deep is deprecated; style the child through its inputs or a CSS custom property"))
    return keep(findings, text)


def lint_template(rel, text):
    findings = []

    def add(offset, rule, msg):
        findings.append((rel, text.count("\n", 0, offset) + 1, rule, msg))

    def blank(m):  # keeps offsets, so line numbers stay right
        return re.sub(r"[^\n]", " ", m.group(0))
    body = re.sub(r"<!--.*?-->", blank, text, flags=re.S)
    body = re.sub(r"\{\{.*?\}\}", blank, body, flags=re.S)

    for tag in re.finditer(r"<[A-Za-z][^<>]*>", body):
        source = tag.group(0)
        for m in TEXT_ATTR.finditer(source):
            name, value = m.group(1), m.group(2)
            if WORD.search(value) and not re.search(rf"\si18n-{re.escape(name)}\b", source):
                add(tag.start() + m.start(), "hardcoded-text",
                    f'{name}="{value[:40]}": translate it (i18n-{name}, or bind it through the translate pipe)')
        if STATIC_STYLE.search(source):
            add(tag.start(), "inline-style", 'no static style="…"; use a class with tokens')

    flow = CONTROL_FLOW.sub(blank, body)
    for m in re.finditer(r">([^<>]+)<", flow):
        words = m.group(1)
        if not WORD.search(re.sub(r"&#?\w+;", "", words)):
            continue
        opening = body.rfind("<", 0, m.start() + 1)
        tag = body[opening:m.start() + 1]
        if tag.startswith("</") or not TRANSLATED.search(tag[:-1] + " "):
            add(m.start(1) + len(words) - len(words.lstrip()), "hardcoded-text",
                f'text "{" ".join(words.split())[:40]}": mark it i18n or use the translate pipe')
    return keep(findings, text)


def lint(path, root, cache):
    """Findings for one file; [] when it isn't in an Angular project or the project hasn't adopted the practice."""
    project, deps = angular_project(path, root)
    text = read(path) if project else None
    if text is None:
        return []
    rel = os.path.relpath(path, root)
    if path.endswith((".scss", ".css")) and not DESIGN_FILE.search(path):
        if project not in cache:
            cache[project] = uses_tokens(project)
        return lint_styles(rel, text) if cache[project] else []
    if path.endswith(".html") and os.path.basename(path) != "index.html" and \
            any(name in deps for name in I18N_PACKAGES):
        return lint_template(rel, text)
    return []


def report(findings, out):
    findings.sort()
    print(f"style-lint: {len(findings)} issue(s). Fix them now (see the angular rule and the angular-ui skill):",
          file=out)
    for rel, line, rule, msg in findings[:40]:
        print(f"  {rel}:{line} [{rule}] {msg}", file=out)
    if len(findings) > 40:
        print(f"  … and {len(findings) - 40} more", file=out)


def main(argv):
    cache = {}
    if argv:
        root = _hookio.repo_root(os.getcwd())
        if argv == ["--all"]:
            projects = {angular_project(p, root)[0] for p in glob.glob(os.path.join(root, "**", "package.json"),
                                                                         recursive=True) if "node_modules" not in p}
            paths = sorted(p for proj in projects if proj for p in source_files(proj, ".scss", ".css", ".html"))
        else:
            paths = [os.path.abspath(a) for a in argv]
        findings = [f for p in paths for f in lint(p, root, cache)]
        if findings:
            report(findings, sys.stdout)
            return 1
        return 0
    try:
        event = _hookio.read_event()
        if event is None or event.tool not in ("Edit", "Write", "MultiEdit"):
            return 0
        root = _hookio.repo_root(event.cwd)
        findings = []
        for ti in event.inputs:
            path = ti.get("file_path") or ""
            if path.endswith((".scss", ".css", ".html")):
                path = os.path.abspath(path if os.path.isabs(path) else os.path.join(event.cwd, path))
                if path.startswith(root + os.sep):
                    findings += lint(path, root, cache)
    except Exception:  # noqa: BLE001 - a lint failure must never get in the way of an edit
        return 0
    if findings:
        report(findings, sys.stderr)
        return 2
    return 0


if __name__ == "__main__":
    sys.exit(main(sys.argv[1:]))
