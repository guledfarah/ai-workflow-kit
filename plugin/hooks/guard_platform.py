#!/usr/bin/env python3
"""Ask before changes to shared platforms, deny irreversible ones, and journal what ran.

Bash hook (Claude Code and Copilot), registered for PreToolUse and PostToolUse:
- PreToolUse denies commands that destroy data or environments: `terraform destroy` / `apply -destroy`,
  `oc|kubectl delete project|namespace|pvc|pv` or `delete --all`, `aws dynamodb delete-table`, `aws s3 rb`,
  `aws s3 rm --recursive`, RDS / CloudFormation / MSK deletes, `az group delete`, `gh repo delete`, `cdk destroy`.
  Those are the user's to run, outside the agent.
- PreToolUse asks before other changes: OpenShift/Kubernetes writes (apply, rollout restart, scale, exec, ...), Helm
  releases, Terraform apply/import/state, AWS writes (put-*, update-*, create-*, invoke, s3 uploads, ...), Azure
  DevOps writes (az pipelines run, az boards work-item update, ...), GitHub writes (workflow run, release, secrets,
  issues), package publishing (`dotnet nuget push`, `npm publish`) and image pushes. Dry runs pass.
  Pull requests (`gh pr`, `az repos pr`) and raw API calls are guard_git's.
- PostToolUse appends one line per change that ran to the repo's journal (`journal` in .claude/ai-kit.json,
  default docs/ops/journal.md), only when that file already exists. The line holds the command's program and verbs,
  never option values, so a secret passed as an option is not recorded.
This guards against mistakes; it isn't a sandbox. Credentials scoped to read-only remain the real control.
"""
import datetime
import os
import re
import sys

sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))
import _hookio  # noqa: E402
import guard_git as gg  # noqa: E402

HOOK = "guard-platform"
ASSIGNMENT = re.compile(r"\w+=.*", re.DOTALL)
PLATFORM_TEXT = re.compile(r"\b(?:oc|kubectl|helm|terraform|tofu|terragrunt|aws|az|gh|npm|pnpm|yarn|dotnet|docker|"
                           r"podman|cdk|sam)\b")

KUBE = {"oc", "kubectl"}
KUBE_VALUED = {"-n", "--namespace", "--context", "--cluster", "--user", "--kubeconfig", "--server", "-s", "--token",
               "-o", "--output", "-f", "--filename", "-l", "--selector", "-c", "--container", "--as", "-p", "--patch",
               "--type", "--replicas", "--image", "--from-literal", "--from-file", "-k", "--kustomize"}
KUBE_WRITE = {"apply", "create", "replace", "patch", "delete", "scale", "autoscale", "edit", "label", "annotate",
              "expose", "set", "taint", "drain", "cordon", "uncordon", "run", "exec", "rsh", "debug", "cp", "attach",
              "adm", "new-app", "new-build", "new-project", "start-build", "cancel-build", "import-image", "tag",
              "secrets", "policy", "rollback", "rollout", "image"}
KUBE_READ_SUB = {"rollout": {"status", "history"}, "adm": {"top", "must-gather"}}
KUBE_GONE = re.compile(r"(?i)^(?:projects?|namespaces?|ns|pvc|persistentvolumeclaims?|pv|persistentvolumes?)(?:/|$)")

TERRAFORM = {"terraform", "tofu", "terragrunt"}
TERRAFORM_WRITE = {"apply", "import", "taint", "untaint", "force-unlock", "state", "workspace"}
TERRAFORM_READ_SUB = {"state": {"list", "show"}, "workspace": {"list", "show", "select"}}

AWS_BOOL = {"--debug", "--no-verify-ssl", "--no-paginate", "--no-sign-request", "--no-cli-pager", "--recursive",
            "--dryrun", "--dry-run", "--no-dry-run", "--force", "--quiet", "--delete"}
AWS_SKIP_SERVICES = {"configure", "sso", "help", "sts"}
AWS_WRITE = re.compile(r"^(?:put|update|delete|create|remove|attach|detach|modify|start|stop|terminate|invoke|publish|"
                       r"send|tag|untag|batch-write|batch-delete|transact-write|execute|restore|reboot|run|deregister|"
                       r"register|associate|disassociate|enable|disable|set|add|revoke|authorize|import|reset|rotate|"
                       r"cancel|purge|replace|copy|upload|deploy)(?:-|$)")
AWS_READ_OPS = {("logs", "start-query"), ("logs", "stop-query"), ("logs", "start-live-tail")}
AWS_GONE = {("dynamodb", "delete-table"), ("s3", "rb"), ("s3api", "delete-bucket"), ("rds", "delete-db-instance"),
            ("rds", "delete-db-cluster"), ("cloudformation", "delete-stack"), ("kafka", "delete-cluster"),
            ("kafka", "delete-cluster-v2")}

AZ_SKIP = {("repos", "pr"), ("devops", "invoke"), ("devops", "configure"), ("login",), ("logout",), ("account",),
           ("config",), ("extension",), ("upgrade",), ("cache",), ("version",)}
AZ_WRITE = {"create", "update", "delete", "run", "queue", "add", "remove", "publish", "set", "import", "reset", "start",
            "stop", "restart", "purge", "cancel", "rename", "lock", "unlock", "enable", "disable", "assign", "grant",
            "revoke", "upload", "deploy", "swap", "rollback"}
AZ_GONE = [("group", "delete"), ("repos", "delete"), ("devops", "project", "delete")]

GH_VALUED = {"-R", "--repo"}
GH_SKIP = {"pr", "api", "auth", "alias", "config", "extension", "completion", "help", "status", "browse", "search"}
GH_WRITE = {"create", "edit", "delete", "close", "reopen", "comment", "transfer", "lock", "unlock", "pin", "unpin",
            "set", "remove", "run", "rerun", "cancel", "upload", "delete-asset", "enable", "disable", "rename",
            "archive", "unarchive", "fork", "sync", "item-add", "item-edit", "item-create", "item-delete",
            "item-archive", "field-create", "field-delete", "link", "unlink", "copy", "develop", "deploy-key"}

PACKAGE_MANAGERS = {"npm", "pnpm", "yarn", "bun"}
PACKAGE_VALUED = {"--prefix", "-C", "--dir", "--cwd", "--filter", "-F", "-w", "--workspace", "--tag", "--access",
                  "--registry", "--otp"}
PACKAGE_WRITE = {"publish", "unpublish", "deprecate", "dist-tag", "owner", "access"}
DOTNET_VALUED = {"-k", "--api-key", "-s", "--source", "--symbol-source", "--symbol-api-key", "-t", "--timeout"}

DENY = ("{what} destroys data or an environment and can't be undone. It is the user's to run, outside the agent, "
        "after a backup and a review of what it removes.")
ASK = ("{what} changes a shared platform, pipeline, work item or published package. Say which resource changes and "
       "what the impact is; approve only if that's intended. Agents investigate read-only (get, describe, logs, "
       "plan, list) and leave changes to people or gated pipelines.")


def verbs_of(rest, valued=(), long_valued=False, bools=()):
    """Non-option words of rest, skipping the values of options that take one.
    long_valued: every --option not in bools takes a value (the aws and az CLIs)."""
    verbs, skip = [], False
    for w in rest:
        if skip:
            skip = False
        elif w.startswith("-") and len(w) > 1:
            skip = "=" not in w and (w in valued or (long_valued and w.startswith("--") and w not in bools))
        else:
            verbs.append(w)
    return verbs


def dry_run(rest):
    return any(w in ("--dry-run", "--dryrun", "--what-if") or (w.startswith("--dry-run=") and w != "--dry-run=none")
               for w in rest)


def kube(name, rest):
    verbs = verbs_of(rest, KUBE_VALUED)
    if not verbs or verbs[0] not in KUBE_WRITE or dry_run(rest):
        return None
    verb = verbs[0]
    if len(verbs) > 1 and verbs[1] in KUBE_READ_SUB.get(verb, ()):
        return None
    if verb == "set" and "--list" in rest:
        return None
    if verb == "delete" and ((len(verbs) > 1 and KUBE_GONE.match(verbs[1])) or "--all" in rest or "-A" in rest):
        return "deny", f"`{name} delete` of a project, namespace or volume, or of everything matching,"
    return "ask", f"`{name} {verb}`"


def helm(rest):
    verbs = verbs_of(rest, {"-n", "--namespace", "--kube-context", "-f", "--values", "--set", "--version"})
    if verbs and verbs[0] in ("install", "upgrade", "uninstall", "delete", "rollback") and not dry_run(rest):
        return "ask", f"`helm {verbs[0]}`"
    return None


def terraform(name, rest):
    verbs = verbs_of(rest)
    if name == "terragrunt" and verbs and verbs[0] in ("run-all", "run"):
        verbs = verbs[1:]
    if not verbs:
        return None
    verb = verbs[0]
    if verb == "destroy" or (verb == "apply" and any(w in ("-destroy", "--destroy") for w in rest)):
        return "deny", f"`{name} destroy`"
    if verb not in TERRAFORM_WRITE or (len(verbs) > 1 and verbs[1] in TERRAFORM_READ_SUB.get(verb, ())):
        return None
    return "ask", f"`{name} {' '.join(verbs[:2]) if verb in TERRAFORM_READ_SUB else verb}`"


def aws(rest):
    verbs = verbs_of(rest, long_valued=True, bools=AWS_BOOL)
    if len(verbs) < 2 or verbs[0] in AWS_SKIP_SERVICES or dry_run(rest):
        return None
    service, op = verbs[0], verbs[1]
    label = f"`aws {service} {op}`"
    if (service, op) in AWS_GONE or (service == "s3" and op == "rm" and "--recursive" in rest):
        return "deny", label
    if service == "s3":
        if op in ("rm", "mb") or (op in ("cp", "mv", "sync") and verbs[-1].startswith("s3://")):
            return "ask", label
        return None
    if (service, op) in AWS_READ_OPS or not AWS_WRITE.match(op):
        return None
    return "ask", label


def az(rest):
    verbs = verbs_of(rest, long_valued=True)
    if not verbs or tuple(verbs[:1]) in AZ_SKIP or tuple(verbs[:2]) in AZ_SKIP:
        return None
    label = f"`az {' '.join(verbs[:4])}`"
    if any(tuple(verbs[:len(g)]) == g for g in AZ_GONE) or (verbs[:3] == ["boards", "work-item", "delete"]
                                                          and "--destroy" in rest):
        return "deny", label
    return ("ask", label) if AZ_WRITE.intersection(verbs[1:4]) else None


def gh(rest):
    verbs = verbs_of(rest, GH_VALUED)
    if len(verbs) < 2 or verbs[0] in GH_SKIP:
        return None
    label = f"`gh {verbs[0]} {verbs[1]}`"
    if verbs[:2] == ["repo", "delete"]:
        return "deny", label
    return ("ask", label) if verbs[1] in GH_WRITE else None


def packages(name, rest):
    verbs = verbs_of(rest, PACKAGE_VALUED)
    if name == "yarn" and verbs[:1] == ["npm"]:
        verbs = verbs[1:]
    if not verbs or verbs[0] not in PACKAGE_WRITE or dry_run(rest):
        return None
    if verbs[0] in ("dist-tag", "owner", "access") and verbs[1:2] in (["ls"], ["list"], ["get"]):
        return None
    return "ask", f"`{name} {verbs[0]}`"


def other(name, rest):
    """dotnet nuget, image pushes and the AWS deploy CLIs."""
    if name == "dotnet":
        verbs = verbs_of(rest, DOTNET_VALUED)
        if verbs[:1] == ["nuget"] and verbs[1:2] in (["push"], ["delete"]):
            return "ask", f"`dotnet nuget {verbs[1]}`"
        return None
    if name in ("docker", "podman", "buildah"):
        return ("ask", f"`{name} push`") if verbs_of(rest)[:1] == ["push"] else None
    if name == "skopeo":
        return ("ask", "`skopeo copy`") if verbs_of(rest)[:1] == ["copy"] else None
    verbs = verbs_of(rest, long_valued=True)
    if name == "cdk" and verbs[:1] == ["destroy"]:
        return "deny", "`cdk destroy`"
    if verbs[:1] and verbs[0] in ("deploy", "bootstrap", "delete", "sync", "remove"):
        return "ask", f"`{name} {verbs[0]}`"
    return None


HANDLERS = {**{n: kube for n in KUBE}, **{n: terraform for n in TERRAFORM}, **{n: packages for n in PACKAGE_MANAGERS},
            **{n: other for n in ("dotnet", "docker", "podman", "buildah", "skopeo", "cdk", "sam", "serverless",
                                  "sls")},
            "helm": lambda _, rest: helm(rest), "aws": lambda _, rest: aws(rest), "az": lambda _, rest: az(rest),
            "gh": lambda _, rest: gh(rest)}


def classify(words, depth=0):
    """(decision, what) for one simple command, or None."""
    start = 0
    while start < len(words) and (words[start] in gg.WRAPPERS or ASSIGNMENT.fullmatch(words[start])):
        start += 1
    # After a wrapper its own options follow (env -u NAME, timeout 60), so every later word may be the command.
    for i in range(start, len(words) if start else min(1, len(words))):
        name, rest = os.path.basename(words[i]).removesuffix(".exe"), words[i + 1:]
        if name in HANDLERS:
            return HANDLERS[name](name, rest)
        if name in gg.SHELLS and depth < 3:
            if name == "eval":
                return assess(" ".join(rest), depth + 1)
            for j, word in enumerate(rest[:-1]):
                if re.fullmatch(r"(?i)-\w*c\w*", word):
                    return assess(rest[j + 1], depth + 1)
    return None


def assess(text, depth=0):
    """The strongest (decision, what) in shell text, deny over ask. Unreadable text that names a CLI asks."""
    try:
        commands = gg.scan(text)
    except ValueError:
        if PLATFORM_TEXT.search(text):
            return "ask", "a command with unbalanced quotes that names a platform CLI"
        return None
    found = [r for r in (classify(words, depth) for words, _ in commands) if r]
    return next((r for r in found if r[0] == "deny"), found[0] if found else None)


def decide(event):
    if event.tool != "Bash" or not event.command:
        return None
    result = assess(event.command)
    if not result:
        return None
    decision, what = result
    what = what[0].upper() + what[1:]
    return decision, (DENY if decision == "deny" else ASK).format(what=what)


SENSITIVE_WORD = re.compile(r"(?i)token|secret|passw|pwd|key|credential|sha256~|://[^/]*@")


def summary(command):
    """The command's program and verbs (no option values), safe to write to a tracked file."""
    try:
        commands = gg.scan(command)
    except ValueError:
        return "(unreadable command)"
    parts = []
    for words, _ in commands:
        words = [w for w in words if not ASSIGNMENT.fullmatch(w) and w not in gg.WRAPPERS]
        if words and classify(words):
            verbs = verbs_of(words[1:], KUBE_VALUED | GH_VALUED | PACKAGE_VALUED | DOTNET_VALUED, long_valued=True,
                             bools=AWS_BOOL)
            # The first word is the CLI's own subcommand (gh secret, oc apply), so it is kept as it is.
            kept = [w if len(w) <= 60 and "=" not in w and (i == 0 or not SENSITIVE_WORD.search(w)) else "…"
                    for i, w in enumerate(verbs[:6])]
            parts.append(" ".join([os.path.basename(words[0])] + kept))
    return "; ".join(parts).replace("|", "\\|").replace("`", "'") or "(no platform change)"


def journal(event):
    """Append one line for a platform change that ran. Silent unless the repo has the journal file."""
    if event.tool != "Bash" or not event.command:
        return
    result = assess(event.command)
    if not result or result[0] != "ask":
        return
    path = _hookio.config(event.cwd).get("journal") or ""
    if not path:
        return
    full = os.path.join(_hookio.repo_root(event.cwd), path)
    if not os.path.isfile(full):
        return
    when = datetime.datetime.now(datetime.timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ")
    with open(full, "a", encoding="utf-8") as f:
        f.write(f"| {when} | agent | `{summary(event.command)}` |\n")


def main():
    """hooks.json runs this with --journal for PostToolUse (the flag, not the event name, picks the mode, because not
    every client names the event)."""
    event = _hookio.read_event()
    if "--journal" in sys.argv[1:] or (event is not None and event.event_name.lower() == "posttooluse"):
        if event is None:
            return
        try:
            journal(event)
        except Exception:  # noqa: BLE001 - the journal never blocks or breaks a command that already ran
            pass
        return
    try:
        result = ("ask", "the hook input could not be read.") if event is None else decide(event)
    except Exception as error:  # noqa: BLE001 - anything unexpected must ask, never allow
        result = ("ask", f"the check failed ({type(error).__name__}), so review this yourself.")
    if result:
        _hookio.respond(event, result[0], result[1], HOOK)


if __name__ == "__main__":
    main()
