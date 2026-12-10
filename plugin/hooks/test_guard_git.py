#!/usr/bin/env python3
"""Offline tests for guard_git.py on both hosts. No network: git, gh and az answers are faked.

Run: python3 -B -I plugin/hooks/test_guard_git.py
"""
import importlib.util
import json
from pathlib import Path
import subprocess
import sys
import unittest

sys.dont_write_bytecode = True
HERE = Path(__file__).resolve().parent
sys.path.insert(0, str(HERE))
spec = importlib.util.spec_from_file_location("guard_git", HERE / "guard_git.py")
gg = importlib.util.module_from_spec(spec)
spec.loader.exec_module(gg)

SHA = "a" * 40
OTHER = "b" * 40
REVIEWS = f"""## Reviews ({SHA[:12]})
- code-reviewer: 1 medium fixed
- security-auditor: clean
- db-specialist: not triggered
- ux-a11y-reviewer: not triggered
- platform-reviewer: not triggered
"""
GITHUB = "https://github.com/contoso/myapp.git"
AZDO = "https://dev.azure.com/contoso/Platform/_git/myapp"
CFG = dict(gg._hookio.DEFAULTS, checks=["ci"], deploy_workflow="deploy.yml")
MERGE = f"gh pr merge 40 --squash --match-head-commit {SHA}"
AZ_MERGE = "az repos pr update --id 40 --status completed --squash true"


def check(name, conclusion="success", started="2026-11-24T10:00:00Z", status="completed"):
    return {"name": name, "status": status, "conclusion": conclusion, "started_at": started}


def changed(path, status="modified", patch="@@ -1 +1 @@\n+x"):
    return {"filename": path, "status": status, "patch": patch}


def policy(name, status="approved", blocking=True, enabled=True):
    return {"status": status, "configuration": {"isBlocking": blocking, "isEnabled": enabled,
                                                "type": {"displayName": name}, "settings": {}}}


class Fake:
    """Stands in for git, gh and az. Defaults describe a pull request that may be merged."""

    def __init__(self, **over):
        self.branch = over.get("branch", "feat/search")
        self.push_ref = over.get("push_ref", "origin/feat/search")
        self.remote = over.get("remote", GITHUB)
        # GitHub
        self.pr = {"number": 40, "state": "OPEN", "isDraft": False, "baseRefName": "main", "body": REVIEWS,
                   "headRefName": "feat/search", "headRefOid": SHA, "isCrossRepository": False, "changedFiles": 1}
        self.pr.update(over.get("pr", {}))
        self.checks = over.get("checks", [check("ci")])
        self.files = over.get("files", [changed("src/MyApp.Api/Orders/GetOrder.cs")])
        if "changedFiles" not in over.get("pr", {}):
            self.pr["changedFiles"] = len(self.files)
        self.behind = over.get("behind", 0)
        self.threads = over.get("threads", [])
        self.deploy = over.get("deploy", {"status": "completed", "conclusion": "success"})
        # Azure DevOps
        self.az_pr = {"pullRequestId": 40, "status": "active", "isDraft": False, "targetRefName": "refs/heads/main",
                      "sourceRefName": "refs/heads/feat/search", "mergeStatus": "succeeded", "description": REVIEWS,
                      "repository": {"name": "myapp"}, "lastMergeSourceCommit": {"commitId": SHA}}
        self.az_pr.update(over.get("az_pr", {}))
        self.policies = over.get("policies", [policy("Build"), policy("Minimum number of reviewers")])
        self.az_threads = over.get("az_threads", [])
        self.diff = over.get("diff", "M\tsrc/MyApp.Api/Orders/GetOrder.cs\n")
        self.spec_patch = over.get("spec_patch", "")
        self.fail = over.get("fail")
        self.calls = []

    def __call__(self, argv, cwd):
        self.calls.append(argv)
        text = " ".join(argv)
        if self.fail and self.fail in text:
            if argv[0] == "git" and "diff" in argv:
                raise subprocess.CalledProcessError(128, argv)
            raise OSError("no answer")
        if argv[0] == "git":
            if "symbolic-ref" in argv:
                return self.branch + "\n"
            if "@{push}" in text:
                if self.push_ref is None:
                    raise subprocess.CalledProcessError(128, argv)
                return self.push_ref + "\n"
            if "get-url" in argv:
                return self.remote + "\n"
            if "--name-status" in argv:
                return self.diff
            if "diff" in argv:
                return self.spec_patch
        if argv[:3] == ["gh", "pr", "view"]:
            return json.dumps(self.pr)
        if "check-runs" in text:
            return json.dumps({"total_count": len(self.checks), "check_runs": self.checks})
        if "/files" in text:
            return json.dumps(self.files if "page=1" in text else [])
        if "/compare/" in text:
            return json.dumps({"behind_by": self.behind})
        if "graphql" in text:
            nodes = [{"isResolved": r} for r in self.threads]
            return json.dumps({"data": {"repository": {"pullRequest": {"reviewThreads": {
                "nodes": nodes, "pageInfo": {"hasNextPage": False}}}}}})
        if "deploy.yml" in text:
            return json.dumps({"workflow_runs": [self.deploy] if self.deploy else []})
        if argv[:4] == ["az", "repos", "pr", "show"]:
            return json.dumps(self.az_pr)
        if argv[:5] == ["az", "repos", "pr", "policy", "list"]:
            return json.dumps(self.policies)
        if "pullRequestThreads" in text:
            return json.dumps({"value": [{"status": s, "isDeleted": False} for s in self.az_threads]})
        raise AssertionError("unexpected call: " + text)


def decide(command, cfg=CFG, **over):
    result = gg.decide(command, "/repo", Fake(**over), cfg)
    return result[0] if result else None


def reason(command, cfg=CFG, **over):
    return gg.decide(command, "/repo", Fake(**over), cfg)[1]


class Hosts(unittest.TestCase):
    def test_remote_urls(self):
        cases = {
            "https://github.com/contoso/myapp.git": ("github", "contoso/myapp"),
            "git@github.com:contoso/myapp.git": ("github", "contoso/myapp"),
            "ssh://git@github.com/contoso/myapp": ("github", "contoso/myapp"),
            "https://dev.azure.com/contoso/Platform/_git/myapp": ("azdo", "https://dev.azure.com/contoso|Platform|myapp"),
            "https://contoso@dev.azure.com/contoso/Platform/_git/myapp": ("azdo", "https://dev.azure.com/contoso|Platform|myapp"),
            "git@ssh.dev.azure.com:v3/contoso/Platform/myapp": ("azdo", "https://dev.azure.com/contoso|Platform|myapp"),
            "https://contoso.visualstudio.com/Platform/_git/myapp": ("azdo", "https://contoso.visualstudio.com|Platform|myapp"),
            "https://contoso.visualstudio.com/DefaultCollection/Platform/_git/myapp":
                ("azdo", "https://contoso.visualstudio.com|Platform|myapp"),
            "contoso@vs-ssh.visualstudio.com:v3/contoso/Platform/myapp":
                ("azdo", "https://contoso.visualstudio.com|Platform|myapp"),
        }
        for url, (kind, ident) in cases.items():
            with self.subTest(url=url):
                host = gg.host_of(url)
                self.assertEqual(host.kind, kind)
                self.assertEqual(host.slug if kind == "github" else f"{host.org_url}|{host.project}|{host.repo}", ident)
        for url in ("https://evil.example/contoso/myapp", "https://github.com.evil.example/contoso/myapp",
                    "https://dev.azure.com/contoso/Platform/myapp", "/srv/git/myapp.git"):
            with self.subTest(url=url):
                self.assertIsNone(gg.host_of(url))


class Push(unittest.TestCase):
    def test_feature_branches_may_be_pushed(self):
        for remote in (GITHUB, AZDO):
            for command in ("git push", "git push origin", "git push origin HEAD", "git push -u origin HEAD",
                            "git push -u origin feat/search", "git push --set-upstream origin fix/tabs",
                            "git push origin docs/specs", "git push -q origin chore/deps",
                            "git push origin HEAD:refs/heads/feat/search", "git push -u origin feat/search 2>&1 | tail -3"):
                with self.subTest(remote=remote, command=command):
                    self.assertEqual(decide(command, remote=remote), "allow")

    def test_main_is_never_pushed(self):
        for command in ("git push origin main", "git push origin feat/x:main", "git push origin HEAD:main",
                        "git push origin HEAD:refs/heads/main", "git push origin :main", "git push -u origin main"):
            with self.subTest(command=command):
                self.assertEqual(decide(command), "deny")

    def test_the_configured_main_is_protected(self):
        cfg = dict(CFG, main="develop")
        self.assertEqual(decide("git push origin develop", cfg), "deny")
        self.assertEqual(decide("git push origin HEAD", cfg, branch="develop"), "deny")

    def test_bare_push_follows_the_real_destination(self):
        self.assertEqual(decide("git push", branch="main", push_ref="origin/main"), "deny")
        self.assertEqual(decide("git push", branch="feat/x", push_ref="origin/main"), "deny")
        self.assertEqual(decide("git push", branch="feat/x", push_ref=None), "allow")

    def test_force_forms_are_refused(self):
        for command in ("git push --force", "git push -f", "git push -uf origin HEAD", "git push --force-with-lease",
                        "git push origin +HEAD:feat/x", "git push --mirror origin"):
            with self.subTest(command=command):
                self.assertEqual(decide(command), "deny")

    def test_everything_else_asks(self):
        for command in ("git push origin v1.0.0", "git push --tags", "git push --all origin", "git push --no-verify",
                        "git push origin --delete feat/x", "git push origin :feat/x", "git push upstream feat/x",
                        "git push origin random-branch", "git push origin feat/x feat/y"):
            with self.subTest(command=command):
                self.assertEqual(decide(command), "ask")

    def test_unknown_remote_asks(self):
        self.assertEqual(decide("git push origin HEAD", remote="https://evil.example/contoso/myapp"), "ask")
        self.assertEqual(decide("git push origin HEAD", fail="get-url"), "ask")


class Shape(unittest.TestCase):
    def test_other_commands_get_no_opinion(self):
        for command in ("ls", "git status -sb", "git stash push -m wip", "git log --grep 'git push'", "dotnet build",
                        "git commit -m 'fix: never git push main'", "gh pr view 40", "gh pr list",
                        "gh api repos/o/r/pulls/40/comments", "az repos pr show --id 40", "az repos pr list",
                        "az repos pr update --id 40 --title x", "az repos pr update --id 40 --auto-complete false",
                        "az boards work-item show --id 12", "echo push"):
            with self.subTest(command=command):
                self.assertIsNone(decide(command))

    def test_publishing_must_be_a_command_on_its_own(self):
        for command in ("git commit -m x && git push", "git push origin HEAD; rm x", "git status\ngit push",
                        "git push origin $(whoami)", "cd /tmp && git push", MERGE + " && echo done", "X=1 git push",
                        "gh pr create --body \"$(cat body.md)\"", AZ_MERGE + " && echo done",
                        "az repos pr create --title \"$(cat t)\""):
            with self.subTest(command=command):
                self.assertEqual(decide(command), "deny")

    def test_wrapped_publishing_is_refused(self):
        for command in ("bash -c 'git push'", "sudo git push", "env git push", "git -C /x push",
                        "git -c alias.p=push p", "bash -c 'gh pr merge 40'", "pwsh -c 'git push'",
                        "sudo az repos pr update --id 40 --status completed"):
            with self.subTest(command=command):
                self.assertEqual(decide(command), "deny")

    def test_merging_around_the_gate_is_refused(self):
        for command in ("gh api -X PUT repos/o/r/pulls/40/merge", "gh api repos/o/r/merges -f base=main -f head=x",
                        "gh api -X PATCH repos/o/r/git/refs/heads/main -f sha=x",
                        "gh api -X PUT repos/o/r/contents/CLAUDE.md -f x=y",
                        "gh api graphql -f query='mutation{mergePullRequest(input:{}){clientMutationId}}'",
                        "az repos ref create --name heads/main --object-id x",
                        "az repos ref delete --name heads/main --object-id x",
                        "az devops invoke --area git --resource pullRequests --http-method PATCH --in-file x.json",
                        "az devops invoke --area git --resource refs --http-method POST --in-file x.json",
                        "az devops invoke --area git --resource=pushes --http-method=POST --in-file x.json"):
            with self.subTest(command=command):
                self.assertEqual(decide(command), "deny")

    def test_other_api_writes_ask(self):
        for command in ("gh api repos/o/r/issues/40/comments -f body='later'", "gh api graphql --input q.json",
                        "gh api graphql -f query='mutation{addComment(input:{}){clientMutationId}}'",
                        "az devops invoke --area wit --resource workItems --http-method PATCH --in-file x.json"):
            with self.subTest(command=command):
                self.assertEqual(decide(command), "ask")
        for command in ("gh api graphql -f query='{viewer{login}}'", "gh api repos/o/r/git/refs/heads/main",
                        "az devops invoke --area git --resource items --http-method GET"):
            with self.subTest(command=command):
                self.assertIsNone(decide(command))

    def test_unbalanced_quotes_ask_only_when_publishing(self):
        self.assertEqual(decide("git push origin 'HEAD"), "ask")
        self.assertIsNone(decide("echo 'HEAD"))


class GitHubCreate(unittest.TestCase):
    def test_pull_request_to_main_is_allowed(self):
        for command in ("gh pr create --base main --title 'feat: x' --body-file /tmp/b.md",
                        "gh pr create -B main -t x -F b.md", "gh pr create --fill --draft"):
            with self.subTest(command=command):
                self.assertEqual(decide(command), "allow")

    def test_other_targets_ask(self):
        for command in ("gh pr create --repo someone/else -t x -b y", "gh pr create --web",
                        "gh pr create --base release -t x", "gh -R someone/else pr create --fill"):
            with self.subTest(command=command):
                self.assertEqual(decide(command), "ask")
        self.assertEqual(decide("gh pr create --fill", branch="main"), "ask")
        self.assertEqual(decide("gh pr create --fill", remote=AZDO), "ask")


class GitHubMerge(unittest.TestCase):
    def test_green_unprotected_pull_request_is_merged(self):
        for command in (MERGE, MERGE + " --delete-branch", f"gh pr merge 40 -s -d --match-head-commit={SHA}"):
            with self.subTest(command=command):
                self.assertEqual(decide(command), "allow")

    def test_command_form(self):
        for command in ("gh pr merge 40", "gh pr merge 40 --squash", f"gh pr merge 40 --merge --match-head-commit {SHA}",
                        MERGE + " --admin", MERGE + " --auto", f"gh pr merge 40 --squash --match-head-commit {SHA[:8]}"):
            with self.subTest(command=command):
                self.assertEqual(decide(command), "deny")
        self.assertEqual(decide(MERGE, remote=AZDO), "ask")

    def test_pull_request_state(self):
        for pr in ({"state": "MERGED"}, {"isDraft": True}, {"baseRefName": "develop"}, {"headRefOid": OTHER}):
            with self.subTest(pr=pr):
                self.assertEqual(decide(MERGE, pr=pr), "deny")
        for pr in ({"isCrossRepository": True}, {"headRefName": "dependabot/nuget/x"}):
            with self.subTest(pr=pr):
                self.assertEqual(decide(MERGE, pr=pr), "ask")

    def test_configured_checks_must_have_succeeded(self):
        for checks in ([], [check("ci", "failure")], [check("ci", "skipped")], [check("ci", None, status="in_progress")],
                       [check("ci"), check("ci", "failure", "2026-11-24T11:00:00Z")]):
            with self.subTest(checks=checks):
                self.assertEqual(decide(MERGE, checks=checks), "deny")
        cfg = dict(CFG, checks=["build", "e2e"])
        self.assertEqual(decide(MERGE, cfg, checks=[check("build")]), "deny")
        self.assertEqual(decide(MERGE, cfg, checks=[check("build"), check("e2e")]), "allow")

    def test_behind_main_and_open_threads_are_refused(self):
        self.assertEqual(decide(MERGE, behind=1), "deny")
        self.assertEqual(decide(MERGE, threads=[True, False]), "deny")
        self.assertEqual(decide(MERGE, threads=[True, True]), "allow")

    def test_deploy_state(self):
        self.assertEqual(decide(MERGE, deploy={"status": "in_progress", "conclusion": None}), "deny")
        self.assertEqual(decide(MERGE, deploy={"status": "completed", "conclusion": "failure"}), "ask")
        self.assertEqual(decide(MERGE, deploy=None), "ask")
        self.assertEqual(decide(MERGE, dict(CFG, deploy_workflow=""), deploy=None), "allow")

    def test_reviews_are_recorded_for_the_head_commit(self):
        for body in ("", REVIEWS.replace(SHA[:12], OTHER[:12]), REVIEWS.replace("platform-reviewer", "x"),
                     REVIEWS.replace("- db-specialist: not triggered", "- db-specialist:"), None):
            with self.subTest(body=body):
                self.assertEqual(decide(MERGE, pr={"body": body}), "deny")

    def test_protected_paths_always_ask(self):
        for path in (".github/workflows/ci.yml", ".claude/settings.json", ".azuredevops/pull_request_template.md",
                     "azure-pipelines/ci.yml", "azure-pipelines.yml", "deploy/overlays/prod/route.yaml", "infra/main.tf",
                     "modules/queue/main.tf", "env/prod.tfvars", "docs/ops/journal.md", "docs/adr/0003-x.md",
                     "CLAUDE.md", "AGENTS.md", ".mcp.json", "Directory.Packages.props", "global.json", "nuget.config",
                     ".npmrc", "web/package-lock.json", "src/MyApp.Api/packages.lock.json", "src/MyApp.Api/MyApp.Api.csproj"):
            with self.subTest(path=path):
                self.assertEqual(decide(MERGE, files=[changed(path)]), "ask")
                self.assertIn(path, reason(MERGE, files=[changed(path)]))

    def test_extra_protected_paths_from_config(self):
        cfg = dict(CFG, protected=[r"src/[^/]+/Security/"])
        self.assertEqual(decide(MERGE, cfg, files=[changed("src/MyApp.Api/Security/Policies.cs")]), "ask")
        self.assertEqual(decide(MERGE, files=[changed("src/MyApp.Api/Security/Policies.cs")]), "allow")

    def test_moving_a_protected_file_away_asks(self):
        moved = dict(changed("old/ci.yml", "renamed"), previous_filename="azure-pipelines/ci.yml")
        self.assertEqual(decide(MERGE, files=[moved]), "ask")

    def test_ordinary_paths_do_not_ask(self):
        for path in ("docs/specs/030-orders.md", "CHANGELOG.md", "web/src/app/orders/orders.component.ts",
                     "src/MyApp.Application/Orders/GetOrder.cs", "docs/data/db2/ORD.ORDERS.sql"):
            with self.subTest(path=path):
                self.assertEqual(decide(MERGE, files=[changed(path)]), "allow")

    def test_approving_a_spec_asks(self):
        patch = "@@ -1,4 +1,4 @@\n-- **Status:** In review\n+- **Status:** Approved (2026-11-24)"
        self.assertEqual(decide(MERGE, files=[changed("docs/specs/030-orders.md", patch=patch)]), "ask")
        patch = "@@ -1,4 +1,4 @@\n-- **Status:** Approved\n+- **Status:** In progress"
        self.assertEqual(decide(MERGE, files=[changed("docs/specs/030-orders.md", patch=patch)]), "allow")

    def test_a_diff_github_did_not_return_asks(self):
        self.assertEqual(decide(MERGE, files=[{"filename": "docs/specs/030-orders.md", "status": "modified"}]), "ask")
        self.assertEqual(decide(MERGE, pr={"changedFiles": 5}), "ask")

    def test_any_failed_lookup_asks(self):
        for call in ("get-url", "pr view", "check-runs", "/files", "/compare/", "graphql", "deploy.yml"):
            with self.subTest(call=call):
                self.assertEqual(decide(MERGE, fail=call), "ask")

    def test_refusals_come_before_questions(self):
        self.assertEqual(decide(MERGE, behind=1, files=[changed("CLAUDE.md")]), "deny")


class AzdoCreate(unittest.TestCase):
    def test_pull_request_to_main_is_allowed(self):
        for command in ("az repos pr create --title 'feat: x' --description 'AB#12' --target-branch main",
                        "az repos pr create --source-branch feat/search --target-branch refs/heads/main --title x",
                        "az repos pr create -t main --title x --work-items 12 --draft true",
                        "az repos pr create --title x --repository myapp --auto-complete false"):
            with self.subTest(command=command):
                self.assertEqual(decide(command, remote=AZDO), "allow")

    def test_auto_complete_or_bypass_is_refused(self):
        for command in ("az repos pr create --title x --auto-complete true", "az repos pr create --title x --auto-complete",
                        "az repos pr create --title x --bypass-policy true --bypass-policy-reason y"):
            with self.subTest(command=command):
                self.assertEqual(decide(command, remote=AZDO), "deny")

    def test_other_targets_ask(self):
        for command in ("az repos pr create --title x --target-branch release",
                        "az repos pr create --title x --repository other", "az repos pr create --title x --web"):
            with self.subTest(command=command):
                self.assertEqual(decide(command, remote=AZDO), "ask")
        self.assertEqual(decide("az repos pr create --title x", remote=AZDO, branch="main"), "ask")
        self.assertEqual(decide("az repos pr create --title x", remote=GITHUB), "ask")


class AzdoMerge(unittest.TestCase):
    def test_green_unprotected_pull_request_is_merged(self):
        for command in (AZ_MERGE, AZ_MERGE + " --delete-source-branch true", AZ_MERGE + " --transition-work-items true",
                        AZ_MERGE + " --auto-complete false", AZ_MERGE + " 2>&1 | tail -2"):
            with self.subTest(command=command):
                self.assertEqual(decide(command, remote=AZDO), "allow")

    def test_command_form(self):
        for command in ("az repos pr update --id 40 --status completed", "az repos pr update --id 40 --status completed "
                        "--squash false", "az repos pr update --id x --status completed --squash true",
                        AZ_MERGE + " --auto-complete true", AZ_MERGE + " --bypass-policy true",
                        "az repos pr update --id 40 --auto-complete true", "az repos pr update --id 40 --auto-complete",
                        "az repos pr update --id 40 --bypass-policy --bypass-policy-reason x"):
            with self.subTest(command=command):
                self.assertEqual(decide(command, remote=AZDO), "deny")
        self.assertEqual(decide(AZ_MERGE, remote=GITHUB), "ask")
        self.assertEqual(decide(AZ_MERGE + " --repository other", remote=AZDO), "allow")  # the PR's own repo is checked

    def test_pull_request_state(self):
        for pr in ({"status": "completed"}, {"isDraft": True}, {"targetRefName": "refs/heads/develop"},
                   {"mergeStatus": "conflicts"}, {"mergeStatus": "failure"}, {"repository": {"name": "other"}},
                   {"lastMergeSourceCommit": {"commitId": OTHER}}):
            with self.subTest(pr=pr):
                self.assertEqual(decide(AZ_MERGE, remote=AZDO, az_pr=pr), "deny")
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, az_pr={"sourceRefName": "refs/heads/random"}), "ask")

    def test_blocking_policies_must_pass(self):
        for policies in ([policy("Build", "rejected")], [policy("Build", "running")], [policy("Build", "queued")],
                         [policy("Build"), policy("Comment resolution", "rejected")]):
            with self.subTest(policies=policies):
                self.assertEqual(decide(AZ_MERGE, remote=AZDO, policies=policies), "deny")
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, policies=[policy("Build"), policy("Optional", "rejected", False)]),
                         "allow")
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, policies=[policy("Build", "notApplicable")]), "allow")
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, policies=[]), "ask")
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, policies=[policy("Build", "rejected", enabled=False)]), "ask")

    def test_open_threads_are_refused(self):
        for threads in (["active"], ["fixed", "pending"]):
            with self.subTest(threads=threads):
                self.assertEqual(decide(AZ_MERGE, remote=AZDO, az_threads=threads), "deny")
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, az_threads=["fixed", "closed", "wontFix", "byDesign"]), "allow")

    def test_reviews_are_recorded_for_the_head_commit(self):
        for body in ("", REVIEWS.replace(SHA[:12], OTHER[:12]), REVIEWS.replace("security-auditor", "x"), None):
            with self.subTest(body=body):
                self.assertEqual(decide(AZ_MERGE, remote=AZDO, az_pr={"description": body}), "deny")

    def test_protected_and_spec_files_ask(self):
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, diff="M\tazure-pipelines/deploy.yml\n"), "ask")
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, diff="R100\tinfra/main.tf\tother/main.tf\n"), "ask")
        approving = "+- **Status:** Approved (2026-12-01)"
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, diff="M\tdocs/specs/010-x.md\n", spec_patch=approving), "ask")
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, diff="M\tdocs/specs/010-x.md\n", spec_patch="+- note"), "allow")

    def test_head_missing_locally_asks(self):
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, fail="--name-status"), "ask")

    def test_any_failed_lookup_asks(self):
        for call in ("get-url", "pr show", "policy list", "pullRequestThreads"):
            with self.subTest(call=call):
                self.assertEqual(decide(AZ_MERGE, remote=AZDO, fail=call), "ask")

    def test_refusals_come_before_questions(self):
        self.assertEqual(decide(AZ_MERGE, remote=AZDO, az_threads=["active"], diff="M\tCLAUDE.md\n"), "deny")


class Hook(unittest.TestCase):
    """End to end through `python3 -I guard_git.py`, in both payload formats."""

    def run_hook(self, stdin):
        done = subprocess.run([sys.executable, "-I", str(HERE / "guard_git.py")], input=stdin, capture_output=True,
                              text=True, timeout=60, cwd=HERE)
        self.assertEqual(done.returncode, 0, done.stderr)
        return json.loads(done.stdout) if done.stdout.strip() else None

    def test_claude_format(self):
        payload = {"tool_name": "Bash", "cwd": str(HERE), "tool_input": {"command": "git push --force origin main"}}
        out = self.run_hook(json.dumps(payload))
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        self.assertTrue(out["hookSpecificOutput"]["permissionDecisionReason"].startswith("guard-git: "))
        payload["tool_input"]["command"] = "git status"
        self.assertIsNone(self.run_hook(json.dumps(payload)))

    def test_copilot_format(self):
        payload = {"toolName": "run_in_terminal", "cwd": str(HERE),
                   "toolArgs": json.dumps({"command": "git push --force origin main"})}
        self.assertEqual(self.run_hook(json.dumps(payload))["permissionDecision"], "deny")
        payload = {"toolName": "bash", "toolArgs": {"command": "bash -c 'git push'"}}
        self.assertEqual(self.run_hook(json.dumps(payload))["permissionDecision"], "deny")

    def test_other_tools_and_unreadable_input(self):
        self.assertIsNone(self.run_hook(json.dumps({"tool_name": "Read", "tool_input": {"file_path": "x"}})))
        self.assertEqual(self.run_hook("not json")["hookSpecificOutput"]["permissionDecision"], "ask")


if __name__ == "__main__":
    unittest.main()
