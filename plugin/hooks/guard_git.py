#!/usr/bin/env python3
"""Decide whether the agent may push, open a pull request or merge one without asking.

PreToolUse hook on Bash. Prints an allow, ask or deny decision, or nothing for every other command. Anything
unexpected becomes "ask". It guards against mistakes; it isn't a sandbox (a script can still call git).

Two git hosts, picked from the `origin` URL:
- GitHub (`gh pr create`, `gh pr merge N --squash --match-head-commit <sha>`);
- Azure DevOps Repos (`az repos pr create`, `az repos pr update --id N --status completed --squash true`).

The rules are the same on both: push only feature branches, never force; open pull requests to main; merge only an
open, non-draft, green pull request with resolved threads, a `## Reviews (<head sha>)` section in its description,
and no protected file (those the user decides); never merge or move branches through the API.
Repo settings (checks, reviewers, extra protected paths, deploy workflow) come from `.claude/ai-kit.json`.
"""
import json
import os
import re
import subprocess
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _hookio  # noqa: E402

BRANCH = re.compile(r"(?:feat|fix|docs|chore)/[A-Za-z0-9][A-Za-z0-9._/-]*")

# The user decides these even when everything is green. Repos add more in .claude/ai-kit.json "protected".
PROTECTED = re.compile(r"""
    \.(?:github|claude|azuredevops|config)/ | azure-pipelines/ | deploy/ | infra/ | docs/(?:ops|adr)/
  | (?:.*/)?azure-pipelines[^/]*\.ya?ml$ | (?:CLAUDE|AGENTS)\.md$ | \.mcp\.json$ | global\.json$
  | (?:.*/)?nuget\.config$ | (?:.*/)?\.npmrc$ | (?:.*/)?Directory\.[^/]+\.props$ | (?:.*/)?packages\.lock\.json$
  | (?:.*/)?package-lock\.json$ | .*\.csproj$ | .*\.tf$ | .*\.tfvars$
""", re.VERBOSE | re.IGNORECASE)

WRAPPERS = {"sudo", "env", "command", "exec", "nohup", "time", "timeout", "xargs", "builtin", "caffeinate",
            "if", "then", "else", "do", "while", "until", "!", "{"}
SHELLS = {"bash", "sh", "zsh", "dash", "ksh", "eval", "pwsh", "powershell"}
PUBLISH_TEXT = re.compile(r"\bgit\b[^;&|\n]*\bpush\b|\bgh\b[^;&|\n]*\bpr\b[^;&|\n]*\b(?:merge|create|new)\b"
                          r"|\baz\b[^;&|\n]*\brepos\b[^;&|\n]*\bpr\b[^;&|\n]*\b(?:create|update)\b")
SUBSTITUTED = re.compile(r"(?:\$\(|`)\s*(?:git\b[^;&|)`\n]*\bpush\b|gh\b[^;&|)`\n]*\bpr\b[^;&|)`\n]*\b(?:merge|create|new)\b"
                         r"|az\b[^;&|)`\n]*\brepos\b[^;&|)`\n]*\bpr\b)")
OUTPUT_TAIL = re.compile(r"\s*(?:2>&1)?\s*(?:\|\s*(?:tail|head)(?:\s+-n?\s*\d+)?)?\s*$")
ALONE = "run it as a plain command on its own: one line, literal values, no wrapper (a trailing `2>&1 | tail -n` is fine)."
API_MERGE = "merging or moving branches through the API bypasses the merge gate; use the pull request command."


class Refuse(Exception):
    pass


class Ask(Exception):
    pass


def run(argv, cwd):
    return subprocess.run(argv, cwd=cwd, capture_output=True, text=True, timeout=30, check=True).stdout


def scan(text):
    """Split shell text into simple commands: a list of (words, active). `active` means an expansion or redirect."""
    commands, words, word, active, quote, i = [], [], None, False, None, 0

    def end_word():
        nonlocal word
        if word is not None:
            words.append(word)
            word = None

    def end_command():
        nonlocal words, active
        end_word()
        if words:
            commands.append((words, active))
        words, active = [], False

    while i < len(text):
        c = text[i]
        if quote == "'":
            if c == "'":
                quote = None
            else:
                word += c
        elif quote == '"':
            if c == '"':
                quote = None
            elif c == "\\" and i + 1 < len(text):
                i += 1
                word += text[i]
            else:
                active = active or c in "$`"
                word += c
        elif c in "'\"":
            quote, word = c, word or ""
        elif c == "\\" and i + 1 < len(text):
            i += 1
            if text[i] != "\n":
                word = (word or "") + text[i]
        elif c in ";&|\n()":
            end_command()
        elif c.isspace():
            end_word()
        else:
            active = active or c in "$`<>"
            word = (word or "") + c
        i += 1
    if quote:
        raise ValueError("unbalanced quote")
    end_command()
    return commands


# ---------------------------------------------------------------------------------------------------------- hosts

class GitHub:
    kind = "github"

    def __init__(self, owner, repo):
        self.slug = f"{owner}/{repo}"


class Azdo:
    kind = "azdo"

    def __init__(self, org_url, project, repo):
        self.org_url, self.project, self.repo = org_url, project, repo


def host_of(url):
    """GitHub or Azdo from a remote URL, or None."""
    url = re.sub(r"\.git$", "", url.strip().rstrip("/"))
    m = re.fullmatch(r"(?:https://(?:[^@/]+@)?github\.com/|git@github\.com:|ssh://git@github\.com/)"
                     r"([\w.-]+)/([\w.-]+)", url)
    if m:
        return GitHub(m.group(1), m.group(2))
    m = re.fullmatch(r"https://(?:[^@/]+@)?dev\.azure\.com/([^/]+)/([^/]+)/_git/([^/]+)", url)
    if m:
        return Azdo(f"https://dev.azure.com/{m.group(1)}", m.group(2), m.group(3))
    m = re.fullmatch(r"(?:git@|ssh://git@)ssh\.dev\.azure\.com:?/?v3/([^/]+)/([^/]+)/([^/]+)", url)
    if m:
        return Azdo(f"https://dev.azure.com/{m.group(1)}", m.group(2), m.group(3))
    m = re.fullmatch(r"https://(?:[^@/]+@)?([\w-]+)\.visualstudio\.com/(?:DefaultCollection/)?([^/]+)/_git/([^/]+)", url)
    if m:
        return Azdo(f"https://{m.group(1)}.visualstudio.com", m.group(2), m.group(3))
    m = re.fullmatch(r"(?:[\w-]+@)?vs-ssh\.visualstudio\.com:v3/([^/]+)/([^/]+)/([^/]+)", url)
    if m:
        return Azdo(f"https://{m.group(1)}.visualstudio.com", m.group(2), m.group(3))
    return None


def origin(cwd, call):
    host = host_of(call(["git", "remote", "get-url", "--push", "origin"], cwd))
    if host is None:
        raise Ask("`origin` isn't a GitHub or Azure DevOps repository.")
    return host


# ------------------------------------------------------------------------------------------------- classification

def git_subcommand(words):
    """(subcommand, has global options) for words after `git`."""
    i = 0
    while i < len(words) and words[i].startswith("-"):
        i += 2 if words[i] in ("-C", "-c", "--git-dir", "--work-tree", "--namespace", "--exec-path") else 1
    return (words[i] if i < len(words) else ""), i > 0


def http_method(words, names):
    method = "GET"
    for index, word in enumerate(words):
        if word in names and index + 1 < len(words):
            method = words[index + 1].upper()
        elif any(word.startswith(n + "=") for n in names if n.startswith("--")):
            method = word.split("=", 1)[1].upper()
        elif "-X" in names and re.fullmatch(r"-X[A-Za-z]+", word):
            method = word[2:].upper()
    return method


def gh_api(words):
    """Refuse `gh api` calls that merge or move a branch; ask before any other write."""
    fields = [w for w in words if w in ("-f", "-F", "--field", "--raw-field", "--input")]
    method = http_method(words, ("-X", "--method"))
    joined = " ".join(words)
    if "graphql" in words:
        if re.search(r"\b(?:merge\w*|createCommitOnBranch|\w*Refs?|enablePullRequestAutoMerge)\s*\(", joined):
            return "deny", API_MERGE
        if "--input" in words or re.search(r"query=@", joined):
            return "ask", "this GraphQL request is in a file, so its content can't be checked."
        if re.search(r"\bmutation\b", joined):
            return "ask", "this GraphQL request changes something on GitHub."
        return None
    if method not in ("GET", "HEAD") or fields:
        if any(re.search(r"/pulls/\d+/merge$|/merges$|/git/refs(?:/|$)|/contents/", w.split("?")[0]) for w in words):
            return "deny", API_MERGE
        return "ask", "this `gh api` call writes to GitHub."
    return None


def az_api(words):
    """Refuse az calls that move branches or merge outside the gate; ask before other REST writes."""
    rest = [w for w in words[1:]]
    if rest[:2] == ["repos", "ref"] and rest[2:3] and rest[2] in ("create", "delete", "lock", "unlock"):
        return "deny", API_MERGE
    if rest[:2] == ["devops", "invoke"]:
        method = http_method(words, ("--http-method",))
        if method in ("GET", "HEAD"):
            return None
        resource = " ".join(words)
        if re.search(r"--resource[ =](?:refs|pushes|pullRequests|merges|items|pullRequestStatuses)\b", resource):
            return "deny", API_MERGE
        return "ask", "this `az devops invoke` call writes to Azure DevOps."
    return None


def az_value(words, name):
    """The value of an az option (`--name value` or `--name=value`), or None."""
    for i, word in enumerate(words):
        if word == name and i + 1 < len(words):
            return words[i + 1]
        if word.startswith(name + "="):
            return word.split("=", 1)[1]
    return None


def falsy(value):
    return str(value).lower() in ("false", "no", "off", "0")


def az_flag_on(words, name):
    """True when an az boolean option is present and not set false (a bare flag means true)."""
    if not any(w == name or w.startswith(name + "=") for w in words):
        return False
    value = az_value(words, name)
    return value is None or value.startswith("-") or not falsy(value)


def az_pr(rest):
    """'create', 'merge' or None for words after `az`."""
    if rest[:3] == ["repos", "pr", "create"]:
        return "create"
    if rest[:3] == ["repos", "pr", "update"]:
        tail = rest[3:]
        if (az_value(tail, "--status") == "completed" or az_flag_on(tail, "--auto-complete")
                or az_flag_on(tail, "--bypass-policy")):
            return "merge"
    return None


def publish_kind(words):
    """'push', 'create' or 'merge' for a plain publishing command, 'wrapped' for a disguised one, else None."""
    head, rest = words[0], words[1:]
    prefixed = False
    while head in WRAPPERS or re.fullmatch(r"\w+=.*", head, re.DOTALL) or (prefixed and re.fullmatch(r"-\S*|\d+\w?", head)):
        prefixed = True
        if not rest:
            return None
        head, rest = rest[0], rest[1:]
    name = os.path.basename(head)
    kind = None
    if name == "git":
        sub, opts = git_subcommand(rest)
        aliased = any(w.startswith("alias.") for w in rest)
        if sub in ("push", "send-pack") or aliased:
            kind = "wrapped" if opts or aliased or sub == "send-pack" else "push"
    elif name == "gh":
        trimmed = list(rest)
        while trimmed and trimmed[0].startswith("-"):
            trimmed = trimmed[2:] if trimmed[0] in ("-R", "--repo") else trimmed[1:]
        if trimmed[:1] == ["pr"] and trimmed[1:2] in (["create"], ["new"], ["merge"]):
            kind = "gh-merge" if trimmed[1] == "merge" else "gh-create"
    elif name == "az":
        found = az_pr(rest)
        kind = f"az-{found}" if found else None
    elif name in SHELLS and any(PUBLISH_TEXT.search(w) for w in rest):
        kind = "wrapped"
    return "wrapped" if kind and (prefixed or name != head) else kind


def options(words, flags, valued):
    """Parse words into (positionals, {option: value}); None if an option isn't listed."""
    positionals, found, i = [], {}, 0
    while i < len(words):
        word = words[i]
        name, eq, value = word.partition("=")
        if not word.startswith("-") or word == "-":
            positionals.append(word)
        elif word in flags:
            found[flags[word]] = True
        elif word in valued and i + 1 < len(words):
            i += 1
            found[valued[word]] = words[i]
        elif eq and name.startswith("--") and name in valued:
            found[valued[name]] = value
        else:
            return None
        i += 1
    return positionals, found


# ------------------------------------------------------------------------------------------------------- push

def current_branch(cwd, call):
    return call(["git", "symbolic-ref", "--quiet", "--short", "HEAD"], cwd).strip()


def destination(branch, short, main):
    name = branch[len("refs/heads/"):] if branch.startswith("refs/heads/") else branch
    if name == main:
        raise Refuse(f"{main} is never pushed directly; push a feature branch and open a pull request.")
    if not BRANCH.fullmatch(name) or ".." in name:
        raise Ask(f"`{short}` is not a feat/, fix/, docs/ or chore/ branch.")


def push(words, cwd, call, cfg):
    for word in words:
        if word.startswith(("--forc", "--mirror", "+")) or re.fullmatch(r"-[a-zA-Z]*f[a-zA-Z]*", word):
            raise Refuse("force pushes are not allowed.")
    parsed = options(words, {"-u": "u", "--set-upstream": "u", "-q": "q", "--quiet": "q", "-v": "v", "--verbose": "v",
                             "--progress": "p"}, {})
    if parsed is None or len(parsed[0]) > 2:
        raise Ask("this push uses options or several refs the guard doesn't cover.")
    remote, ref = (parsed[0] + [None, None])[:2]
    if remote not in (None, "origin"):
        raise Ask("the push doesn't go to `origin`.")
    main = cfg["main"]
    if ref is None or ref == "HEAD":
        target = current_branch(cwd, call)
        destination(target, target, main)
        if ref is None:
            try:
                tracked = call(["git", "rev-parse", "--abbrev-ref", "@{push}"], cwd).strip()
            except subprocess.CalledProcessError:
                tracked = "origin/" + target  # nothing tracked yet: git pushes the branch to its own name
            if not tracked.startswith("origin/"):
                raise Ask("the push doesn't go to `origin`.")
            destination(tracked[len("origin/"):], tracked, main)
    else:
        source, colon, target = ref.partition(":")
        destination(target if colon else source, ref, main)
        if colon and not source:
            raise Ask("this deletes a remote branch.")
    origin(cwd, call)
    return "pushes a feature branch"


# ----------------------------------------------------------------------------------------------------- create

def gh_create(words, cwd, call, cfg):
    parsed = options(words[2:], {
        "--fill": "fill", "-f": "fill", "--fill-first": "fill", "--draft": "draft", "-d": "draft"}, {
        "--base": "base", "-B": "base", "--head": "head", "-H": "head", "--title": "title", "-t": "title", "--body": "body",
        "-b": "body", "--body-file": "body", "-F": "body", "--label": "label", "-l": "label", "--assignee": "assignee",
        "-a": "assignee", "--reviewer": "reviewer", "-r": "reviewer"})
    if words[0] != "pr" or parsed is None or parsed[0]:
        raise Ask("this pull request uses options the guard doesn't cover.")
    if origin(cwd, call).kind != "github":
        raise Ask("`origin` isn't on GitHub; use `az repos pr create`.")
    found = parsed[1]
    if found.get("base", cfg["main"]) != cfg["main"]:
        raise Ask(f"the pull request doesn't target {cfg['main']}.")
    head = found.get("head") or current_branch(cwd, call)
    if not BRANCH.fullmatch(head):
        raise Ask(f"`{head}` is not a feat/, fix/, docs/ or chore/ branch.")
    return f"opens a pull request to {cfg['main']}"


AZ_COMMON = {"--org": "org", "--organization": "org", "--project": "project", "-p": "project", "--repository": "repo",
             "-r": "repo", "--detect": "detect", "--output": "output", "-o": "output", "--query": "query"}


def az_create(words, cwd, call, cfg):
    valued = dict(AZ_COMMON, **{
        "--source-branch": "source", "-s": "source", "--target-branch": "target", "-t": "target", "--title": "title",
        "--description": "description", "-d": "description", "--draft": "draft", "--work-items": "work", "--labels": "labels",
        "--reviewers": "reviewers", "--required-reviewers": "reviewers", "--optional-reviewers": "reviewers",
        "--delete-source-branch": "delete", "--squash": "squash", "--merge-commit-message": "message",
        "--transition-work-items": "transition", "--open": "open", "--auto-complete": "auto",
        "--bypass-policy": "bypass", "--bypass-policy-reason": "bypass"})
    # A bare `--auto-complete` (az reads it as true) leaves no value to parse, so look for the flags first.
    if az_flag_on(words[3:], "--auto-complete") or az_flag_on(words[3:], "--bypass-policy"):
        raise Refuse("auto-complete and policy bypass skip the merge gate; open the pull request without them.")
    # --description takes several words in az; they arrive as extra positionals, which is fine.
    parsed = options(words[3:], {"--open": "open"}, valued)
    if parsed is None:
        raise Ask("this pull request uses options the guard doesn't cover.")
    found = parsed[1]
    if not falsy(found.get("auto", "false")) or not falsy(found.get("bypass", "false")):
        raise Refuse("auto-complete and policy bypass skip the merge gate; open the pull request without them.")
    host = origin(cwd, call)
    if host.kind != "azdo":
        raise Ask("`origin` isn't on Azure DevOps; use `gh pr create`.")
    if found.get("repo") not in (None, host.repo):
        raise Ask("the pull request is for another repository.")
    target = re.sub(r"^refs/heads/", "", found.get("target", cfg["main"]))
    if target != cfg["main"]:
        raise Ask(f"the pull request doesn't target {cfg['main']}.")
    source = re.sub(r"^refs/heads/", "", found.get("source") or current_branch(cwd, call))
    if not BRANCH.fullmatch(source):
        raise Ask(f"`{source}` is not a feat/, fix/, docs/ or chore/ branch.")
    return f"opens a pull request to {cfg['main']}"


# ------------------------------------------------------------------------------------------------------ merge

def protected(path, cfg):
    return bool(PROTECTED.match(path) or any(re.match(p, path) for p in cfg["protected"]))


def file_questions(files, cfg):
    """Reasons the user must decide about these files: [(path, previous path, patch or None)]."""
    asks = []
    for path, previous, patch in files:
        for p in (path, previous or ""):
            if p and protected(p, cfg):
                asks.append(f"{p} is protected")
        if path.startswith("docs/specs/"):
            if patch is None:
                asks.append(f"{path}: its diff couldn't be read")
            elif re.search(r"^\+.*\*\*Status:\*\*\s*Approved", patch, re.MULTILINE):
                asks.append(f"{path} becomes Approved")
    return asks


def reviews_problem(body, sha, cfg):
    missing = [r for r in cfg["reviewers"] if not re.search(rf"^[-*]\s*`?{re.escape(r)}`?:[ \t]*\S", body, re.MULTILINE)]
    if missing or not re.search(rf"^#+ Reviews \(`?{sha[:7]}", body, re.MULTILINE):
        return (f"the description needs a `## Reviews ({sha[:12]})` section with a result or \"not triggered\" for "
                + ", ".join(missing or cfg["reviewers"]))
    return None


def gh_json(call, cwd, path):
    return json.loads(call(["gh", "api", path], cwd))


def check_problem(name, runs):
    """Why the named GitHub check isn't green on the commit, or None."""
    mine = [r for r in runs if r["name"] == name and r["conclusion"] not in ("skipped", "cancelled")]
    if not mine:
        return f"`{name}` hasn't run on that commit"
    if any(r["status"] != "completed" for r in mine):
        return f"`{name}` is still running"
    latest = max(mine, key=lambda r: r["started_at"] or "")
    return None if latest["conclusion"] == "success" else f"`{name}` ended as {latest['conclusion']}"


def gh_merge(words, cwd, call, cfg):
    parsed = options(words[2:], {"--squash": "squash", "-s": "squash", "--delete-branch": "delete", "-d": "delete",
                                 "--admin": "banned", "--auto": "banned", "--merge": "banned", "-m": "banned",
                                 "--rebase": "banned", "-r": "banned"},
                     {"--match-head-commit": "sha", "--subject": "subject", "-t": "subject", "--body": "body", "-b": "body"})
    if words[0] != "pr" or parsed is None:
        raise Ask("this merge uses options the guard doesn't cover.")
    positionals, found = parsed
    sha = str(found.get("sha", ""))
    if (found.get("banned") or not found.get("squash") or not re.fullmatch(r"[0-9a-f]{40}", sha)
            or len(positionals) != 1 or not positionals[0].isdigit()):
        raise Refuse("use `gh pr merge <number> --squash --match-head-commit <full sha>`.")
    host = origin(cwd, call)
    if host.kind != "github":
        raise Ask("`origin` isn't on GitHub; use `az repos pr update`.")
    repo, number, main = host.slug, positionals[0], cfg["main"]
    pr = json.loads(call(["gh", "pr", "view", number, "--repo", repo, "--json", "number,state,isDraft,baseRefName,"
                          "headRefName,headRefOid,isCrossRepository,body,changedFiles"], cwd))
    refusals, asks = [], []
    if pr["state"] != "OPEN" or pr["isDraft"] or pr["baseRefName"] != main:
        refusals.append(f"the pull request isn't open, is a draft or doesn't target {main}")
    if pr["headRefOid"] != sha:
        refusals.append("the commit isn't the pull request's head")
    runs = gh_json(call, cwd, f"repos/{repo}/commits/{sha}/check-runs?per_page=100")
    if runs["total_count"] > len(runs["check_runs"]):
        asks.append("GitHub didn't list every check")
    refusals += [p for p in (check_problem(name, runs["check_runs"]) for name in cfg["checks"]) if p]
    if gh_json(call, cwd, f"repos/{repo}/compare/{main}...{sha}")["behind_by"] != 0:
        refusals.append(f"the branch is behind {main}; merge {main} in and let CI run again")
    owner, name = repo.split("/")
    threads = json.loads(call(["gh", "api", "graphql", "-f", "query=query{repository(owner:\"%s\",name:\"%s\"){"
                               "pullRequest(number:%s){reviewThreads(first:100){nodes{isResolved} pageInfo{hasNextPage}}}}}"
                               % (owner, name, number)], cwd))["data"]["repository"]["pullRequest"]["reviewThreads"]
    if not all(t["isResolved"] for t in threads["nodes"]):
        refusals.append("review threads are unresolved")
    if threads["pageInfo"]["hasNextPage"]:
        asks.append("there are more than 100 review threads")
    problem = reviews_problem(pr["body"] or "", sha, cfg)
    if problem:
        refusals.append(problem)
    if cfg["deploy_workflow"]:
        deploys = gh_json(call, cwd, f"repos/{repo}/actions/workflows/{cfg['deploy_workflow']}/runs?branch={main}"
                                     "&per_page=1")["workflow_runs"]
        if not deploys:
            asks.append(f"no deploy run on {main} was found")
        elif deploys[0]["status"] != "completed":
            refusals.append(f"{main} is still deploying; wait for it")
        elif deploys[0]["conclusion"] != "success":
            asks.append(f"{main} is red (the last deploy ended as {deploys[0]['conclusion']})")
    if pr["isCrossRepository"] or not BRANCH.fullmatch(pr["headRefName"]):
        asks.append("the branch isn't one of the project's feat/, fix/, docs/ or chore/ branches")
    if refusals:
        raise Refuse("not ready: " + "; ".join(refusals) + ".")
    files, page = [], 1
    while page <= 30:
        batch = gh_json(call, cwd, f"repos/{repo}/pulls/{number}/files?per_page=100&page={page}")
        files += batch
        if len(batch) < 100:
            break
        page += 1
    if len(files) != pr["changedFiles"]:
        raise Ask("GitHub didn't list every changed file.")
    asks += file_questions([(f["filename"], f.get("previous_filename"), f.get("patch")) for f in files], cfg)
    if asks:
        raise Ask("green, but you decide: " + "; ".join(asks[:12]) + ("; and more." if len(asks) > 12 else "."))
    return "every merge condition holds"


OPEN_THREAD = ("active", "pending")
POLICY_OK = ("approved", "notApplicable")


def local_files(cwd, call, base, sha):
    """[(path, previous, patch)] from the local clone: Azure DevOps has no single call for a PR's file diffs."""
    names = call(["git", "diff", "--name-status", "-M", f"{base}...{sha}"], cwd)
    files = []
    for line in names.splitlines():
        parts = line.split("\t")
        if parts[0].startswith("R") and len(parts) == 3:
            files.append((parts[2], parts[1], None))
        elif len(parts) == 2:
            files.append((parts[1], None, None))
    spec_patch = None
    if any(p.startswith("docs/specs/") for p, _, _ in files):
        spec_patch = call(["git", "diff", f"{base}...{sha}", "--", "docs/specs/"], cwd)
    return [(p, prev, spec_patch if p.startswith("docs/specs/") else patch) for p, prev, patch in files]


def az_merge(words, cwd, call, cfg):
    valued = dict(AZ_COMMON, **{
        "--id": "id", "--status": "status", "--squash": "squash", "--delete-source-branch": "delete",
        "--merge-commit-message": "message", "--transition-work-items": "transition", "--auto-complete": "auto",
        "--bypass-policy": "bypass", "--bypass-policy-reason": "bypass"})
    if az_flag_on(words[3:], "--auto-complete") or az_flag_on(words[3:], "--bypass-policy"):
        raise Refuse("auto-complete and policy bypass skip the merge gate.")
    parsed = options(words[3:], {}, valued)
    if parsed is None:
        raise Ask("this merge uses options the guard doesn't cover.")
    found = parsed[1]
    if (found.get("status") != "completed" or str(found.get("squash", "")).lower() != "true"
            or not str(found.get("id", "")).isdigit()):
        raise Refuse("use `az repos pr update --id <number> --status completed --squash true`.")
    host = origin(cwd, call)
    if host.kind != "azdo":
        raise Ask("`origin` isn't on Azure DevOps; use `gh pr merge`.")
    number, main = found["id"], cfg["main"]
    org = ["--org", host.org_url, "--output", "json"]
    pr = json.loads(call(["az", "repos", "pr", "show", "--id", number] + org, cwd))
    refusals, asks = [], []
    if pr.get("repository", {}).get("name") != host.repo:
        refusals.append("the pull request belongs to another repository")
    if pr["status"] != "active" or pr.get("isDraft") or pr["targetRefName"] != f"refs/heads/{main}":
        refusals.append(f"the pull request isn't active, is a draft or doesn't target {main}")
    if pr.get("mergeStatus") not in (None, "succeeded", "notSet", "queued"):
        refusals.append(f"its merge status is {pr['mergeStatus']}; merge {main} in")
    sha = pr["lastMergeSourceCommit"]["commitId"]
    policies = json.loads(call(["az", "repos", "pr", "policy", "list", "--id", number] + org, cwd))
    blocking = [p for p in policies if (p.get("configuration") or {}).get("isBlocking")
                and (p.get("configuration") or {}).get("isEnabled", True)]
    if not blocking:
        asks.append("the target branch has no blocking policies (build validation, reviewers)")
    for p in blocking:
        status = p.get("status")
        label = ((p.get("configuration") or {}).get("settings") or {}).get("displayName") \
            or ((p.get("configuration") or {}).get("type") or {}).get("displayName") or "a policy"
        if status in ("running", "queued"):
            refusals.append(f"`{label}` is still running")
        elif status not in POLICY_OK:
            refusals.append(f"`{label}` is {status}")
    threads = json.loads(call([
        "az", "devops", "invoke", "--area", "git", "--resource", "pullRequestThreads", "--route-parameters",
        f"project={host.project}", f"repositoryId={host.repo}", f"pullRequestId={number}", "--http-method", "GET",
        "--api-version", "7.1"] + org, cwd))
    if any(t.get("status") in OPEN_THREAD and not t.get("isDeleted") for t in threads.get("value", [])):
        refusals.append("review threads are unresolved")
    problem = reviews_problem(pr.get("description") or "", sha, cfg)
    if problem:
        refusals.append(problem)
    source = re.sub(r"^refs/heads/", "", pr.get("sourceRefName", ""))
    if pr.get("forkSource") or not BRANCH.fullmatch(source):
        asks.append("the branch isn't one of the project's feat/, fix/, docs/ or chore/ branches")
    if refusals:
        raise Refuse("not ready: " + "; ".join(refusals) + ".")
    try:
        files = local_files(cwd, call, f"origin/{main}", sha)
    except subprocess.CalledProcessError:
        raise Ask(f"the head commit {sha[:12]} isn't in the local clone; fetch, then retry.")
    asks += file_questions(files, cfg)
    if asks:
        raise Ask("green, but you decide: " + "; ".join(asks[:12]) + ("; and more." if len(asks) > 12 else "."))
    return f"every merge condition holds for {sha[:12]}"


# --------------------------------------------------------------------------------------------------- dispatch

def evaluate(command, cwd, call, cfg):
    command = command.replace("\\\n", " ")  # line continuations
    try:
        commands = scan(command)
    except ValueError:
        if PUBLISH_TEXT.search(command):
            raise Ask("the command has unbalanced quotes, so it can't be checked.")
        return None
    kinds = [publish_kind(words) for words, _ in commands]
    if SUBSTITUTED.search(command) and any(active for _, active in commands):
        raise Refuse(ALONE)
    for words, _ in commands:
        name = os.path.basename(words[0])
        verdict = gh_api(words) if name == "gh" and "api" in words[1:4] else az_api(words) if name == "az" else None
        if verdict:
            return verdict
    if not any(kinds):
        return None
    if "wrapped" in kinds:
        raise Refuse(ALONE)
    plain = OUTPUT_TAIL.sub("", command.strip())
    alone = scan(plain)
    if len(alone) != 1 or alone[0][1] or re.search(r"[;&|()\n]", re.sub(r"'[^']*'|\"[^\"]*\"", "", plain)):
        raise Refuse(ALONE)
    words = alone[0][0]
    handler = {"push": lambda: push(words[2:], cwd, call, cfg), "gh-create": lambda: gh_create(words[1:], cwd, call, cfg),
               "gh-merge": lambda: gh_merge(words[1:], cwd, call, cfg),
               "az-create": lambda: az_create(words[1:], cwd, call, cfg),
               "az-merge": lambda: az_merge(words[1:], cwd, call, cfg)}[publish_kind(words)]
    return "allow", handler()


def decide(command, cwd, call=run, cfg=None):
    """(decision, reason), or None when the command publishes nothing."""
    try:
        return evaluate(command, cwd, call, cfg or _hookio.config(cwd))
    except Refuse as why:
        return "deny", str(why)
    except Ask as why:
        return "ask", str(why)
    except Exception as error:  # noqa: BLE001 - anything unexpected must ask, never allow
        return "ask", f"the check failed ({type(error).__name__}), so review this yourself."


def main():
    def check(event):
        if event.tool != "Bash":
            return None
        if event.command is None:
            return "ask", "the command could not be read."
        return decide(event.command, event.cwd)
    _hookio.run_guard("guard-git", check)


if __name__ == "__main__":
    main()
