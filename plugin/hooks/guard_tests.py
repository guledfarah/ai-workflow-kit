#!/usr/bin/env python3
"""Send test runs through `kit-test`, and let the user decide when a test is skipped or focused.

PreToolUse hook on Bash and Edit/Write (Claude Code and Copilot):
- Bash: denies running tests outside `kit-test`: `dotnet test`, `dotnet run` on a test project, a test executable or
  assembly run directly; `npm|pnpm|yarn|bun test`, `npm run test*`, `ng test`, `nx test` / `nx run-many -t test`,
  `vitest`, `jest`, `karma start` (also behind npx, wrappers, shells and chains). Help and listing are fine.
  `kit-test` runs one suite at a time, never in watch mode, reports a stuck test within seconds and unsets secrets;
  a plain `ng test` waits in watch mode for ever. Playwright e2e runs are not guarded.
- Edit/Write on C# test files: asks when the change adds a skip (Skip =, Explicit = true, Assert.Skip, [Ignore],
  Assert.Ignore/Inconclusive). On *.spec.ts / *.test.ts: asks when it adds .skip, .only, .fixme, xit/xdescribe or
  fit/fdescribe, because a skipped or focused test hides failures from every run.
Prints a deny or ask decision, or nothing. This guards against mistakes; it isn't a sandbox.
"""
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _hookio  # noqa: E402
import guard_git as gg  # noqa: E402

HOOK = "guard-tests"
ASSIGNMENT = re.compile(r"\w+=.*", re.DOTALL)
TEST_PROJECT = re.compile(r"[\w.-]*\.Tests?(?:\.[\w-]+)?(?:\.dll|\.exe)?|[\w.-]*Tests(?:\.dll|\.exe)?")
LISTING = {"--help", "-h", "-?", "--list-tests", "--listTests"}
JS_RUNNERS = {"vitest", "jest", "karma"}
RUN_TEXT = re.compile(r"\b(?:dotnet|npm|pnpm|yarn|bun|npx|ng|nx|vitest|jest|karma)\b[^;&|\n]*\b(?:test|run|t|start)\b"
                      r"|\b(?:vitest|jest)\b|/bin/\S*Tests\b")
CS_TEST_FILE = re.compile(r"(?i)(?:^|/)(?:tests?|[^/]*\.tests?(?:\.[^/]+)?|[^/]*tests)/.*\.cs$")
TS_TEST_FILE = re.compile(r"\.(?:spec|test|e2e-spec)\.[cm]?[jt]sx?$")
CS_SKIP = re.compile(r"\b(?:Skip(?:Unless|When|Exceptions)?\s*=(?!=)|Explicit\s*=\s*true)"
                     r"|\bAssert\.(?:Skip(?:Unless|When)?|Ignore|Inconclusive)\s*\(|[\[,]\s*Ignore(?:Attribute)?\s*[(\]]")
TS_SKIP = re.compile(r"\b(?:it|describe|test|context|suite)(?:\.describe)?\.(?:skip|only|fixme)\s*\("
                     r"|\b[xf](?:it|describe|test)\s*\(")
USE_WRAPPER = ("run tests through `kit-test` (on PATH from the ai-kit plugin; `kit-test --help`). It runs one suite at "
               "a time and never in watch mode, reports a stuck test within seconds and unsets secrets. Examples: "
               "`kit-test dotnet MyApp.Api.Tests -- --filter-class '*OrderTests'`, `kit-test web`, `kit-test all`. "
               "Run it in the background and watch its output.")
ASK_SKIP = ("this change skips or focuses a test (Skip, Explicit, Ignore, .skip, .only, xit or fit), which hides "
            "failures from every run. Allow it only with a reason and a plan to bring the test back.")


# Options whose value is a separate word (`npm --prefix web run test`), so the value isn't read as the verb.
VALUE_OPTIONS = {"--prefix", "-C", "--dir", "--cwd", "--filter", "-F", "-w", "--workspace", "-p", "--package",
                 "--project", "-c", "--configuration", "-f", "--framework", "-t", "--target", "--targets"}


def verbs_of(rest):
    verbs, skip = [], False
    for w in rest:
        if skip:
            skip = False
        elif w in VALUE_OPTIONS:
            skip = True
        elif not w.startswith("-"):
            verbs.append(w)
    return verbs


def js_runs_tests(name, rest):
    """True/False for a JS tool `name` with arguments `rest`; None when `name` isn't one."""
    verbs = verbs_of(rest)
    if LISTING.intersection(rest):
        return False
    if name in ("npm", "pnpm", "yarn", "bun"):
        if not verbs:
            return False
        if verbs[0] in ("test", "t", "tst"):
            return True
        if verbs[0] in ("run", "run-script") and len(verbs) > 1:
            return bool(re.match(r"test(?:$|[:\-_.])", verbs[1]))
        if verbs[0] in ("exec", "dlx", "x") and len(verbs) > 1:
            i = rest.index(verbs[1])
            return bool(js_runs_tests(os.path.basename(verbs[1]), rest[i + 1:]))
        if name == "yarn" and verbs[0] in JS_RUNNERS | {"ng", "nx"}:
            return bool(js_runs_tests(verbs[0], rest[rest.index(verbs[0]) + 1:]))
        return False
    if name in ("npx", "bunx"):
        if not verbs:
            return False
        i = rest.index(verbs[0])
        return bool(js_runs_tests(os.path.basename(verbs[0]).split("@")[0], rest[i + 1:]))
    if name == "ng":
        return bool(verbs) and verbs[0] in ("test", "t")
    if name == "nx":
        if not verbs:
            return False
        if verbs[0] == "test":
            return True
        if verbs[0] == "run" and len(verbs) > 1:
            return bool(re.search(r":test(?::|$)", verbs[1]))
        if verbs[0] in ("run-many", "affected"):
            return any(re.search(r"(?:^|[=,])test(?:,|$)", w) for w in rest)
        return bool(re.search(r":test(?::|$)", verbs[0]))
    if name in ("vitest", "jest"):
        return not verbs or verbs[0] not in ("list", "init", "--version")
    if name == "karma":
        return bool(verbs) and verbs[0] in ("start", "run")
    return None


def runs_tests(words, depth):
    """True when the simple command `words` runs tests outside kit-test."""
    start = 0
    while start < len(words) and (words[start] in gg.WRAPPERS or ASSIGNMENT.fullmatch(words[start])):
        start += 1
    # After a wrapper its own options follow (env -u NAME, timeout 60), so every later word may be the command.
    for i in range(start, len(words) if start else min(1, len(words))):
        name, rest = os.path.basename(words[i]), words[i + 1:]
        if name in ("dotnet", "dotnet.exe"):
            verbs = verbs_of(rest)
            if LISTING.intersection(rest) or not verbs:
                return False
            if verbs[0] == "test" or (verbs[0] == "run" and any(TEST_PROJECT.fullmatch(os.path.basename(w))
                                                                 for w in rest)):
                return True
            target = verbs[1] if verbs[0] == "exec" and len(verbs) > 1 else verbs[0]
            return bool(TEST_PROJECT.fullmatch(os.path.basename(target)) and target.endswith((".dll", ".exe")))
        if TEST_PROJECT.fullmatch(name) and ("/bin/" in words[i] or words[i].startswith("./")):
            return not LISTING.intersection(rest)
        js = js_runs_tests(name, rest)
        if js is not None:
            return js
        if name in gg.SHELLS and depth < 3:
            if name == "eval":
                return runs_in(" ".join(rest), depth + 1)
            return any(runs_in(rest[j + 1], depth + 1) for j, word in enumerate(rest[:-1])
                       if re.fullmatch(r"(?i)-\w*c\w*", word))
    return False


def runs_in(text, depth=0):
    """True when shell text runs tests outside kit-test; None when it can't be read and may."""
    try:
        commands = gg.scan(text)
    except ValueError:
        return None if RUN_TEXT.search(text) else False
    results = [runs_tests(words, depth) for words, _ in commands]
    return True if any(results) else (None if None in results else False)


def resolve(path, cwd):
    return path if os.path.isabs(path) else os.path.join(cwd, path)


def adds_skip(event, ti):
    path = (ti.get("file_path") or "").replace("\\", "/")
    if CS_TEST_FILE.search(path):
        skip = CS_SKIP
    elif TS_TEST_FILE.search(path):
        skip = TS_SKIP
    else:
        return False
    if event.tool == "Write":
        try:
            with open(resolve(path, event.cwd), encoding="utf-8") as f:
                before = f.read()
        except (OSError, UnicodeDecodeError):
            before = ""
        pairs = [(before, ti.get("content") or "")]
    elif ti.get("edits"):
        pairs = [(e.get("old_string") or "", e.get("new_string") or "") for e in ti["edits"] if isinstance(e, dict)]
    else:
        pairs = [(ti.get("old_string") or "", ti.get("new_string") or "")]
    return any(len(skip.findall(new)) > len(skip.findall(old)) for old, new in pairs)


def decide(event):
    """(decision, reason) or None."""
    if event.tool == "Bash":
        if not event.command:
            return None
        verdict = runs_in(event.command)
        if verdict is None:
            return "ask", "the command has unbalanced quotes, so it can't be checked; if it runs tests, " + USE_WRAPPER
        return ("deny", USE_WRAPPER) if verdict else None
    if event.tool in ("Edit", "Write", "MultiEdit") and any(adds_skip(event, ti) for ti in event.inputs):
        return "ask", ASK_SKIP
    return None


if __name__ == "__main__":
    _hookio.run_guard(HOOK, decide)
