"""Tests for guard_platform.py. Run: python3 -B -I plugin/hooks/test_guard_platform.py"""
import json
import os
import subprocess
import sys
import tempfile
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import guard_platform as gp  # noqa: E402

DENIED = [
    "terraform destroy", "terraform -chdir=infra destroy -auto-approve", "terraform apply -destroy", "tofu destroy",
    "terragrunt run-all destroy", "oc delete project myapp-dev", "kubectl delete namespace myapp",
    "kubectl delete ns/myapp", "oc delete pvc data-0", "oc delete pods --all -n myapp",
    "aws dynamodb delete-table --table-name Orders", "aws --region eu-west-1 dynamodb delete-table --table-name X",
    "aws s3 rb s3://bucket --force", "aws s3 rm s3://bucket/prefix --recursive",
    "aws cloudformation delete-stack --stack-name x", "az group delete -n rg", "gh repo delete owner/repo",
    "cdk destroy", "ls && terraform destroy", "bash -c 'terraform destroy'", "env AWS_PROFILE=x terraform destroy",
    "oc apply -f a.yaml; oc delete project x",
]

ASKED = [
    "oc apply -f deploy/api.yaml", "kubectl -n myapp apply -k deploy/overlays/dev", "oc rollout restart deploy/api",
    "oc rollout undo deploy/api", "oc scale deploy/api --replicas=0", "oc set image deploy/api api=img:2",
    "oc set env deploy/api FLAG=1", "oc delete pod api-0", "kubectl patch deploy api -p '{}'", "oc exec api-0 -- ls",
    "oc rsh api-0", "oc label pod api-0 a=b", "oc new-app img", "oc start-build api",
    "helm upgrade --install api charts/api", "helm uninstall api", "helm rollback api 3",
    "terraform apply", "terraform apply tfplan", "terraform import aws_s3_bucket.b b", "terraform state rm x",
    "terraform state mv a b", "terraform taint x", "terraform workspace new prod",
    "aws lambda invoke --function-name f out.json", "aws lambda update-function-code --function-name f --zip-file x",
    "aws dynamodb put-item --table-name T --item '{}'", "aws dynamodb delete-item --table-name T --key '{}'",
    "aws sqs send-message --queue-url u --message-body b", "aws s3 cp a.txt s3://bucket/a.txt", "aws s3 rm s3://b/a",
    "aws s3 sync dist s3://bucket", "aws ssm put-parameter --name n --value v", "aws kafka update-broker-count",
    "aws --profile dev lambda create-function --function-name f",
    "az pipelines run --name ci", "az boards work-item update --id 12 --state Done",
    "az boards work-item create --title t --type Bug", "az pipelines variable-group variable update --id 1 --name n",
    "az repos create --name r", "gh workflow run deploy.yml", "gh release create v1.0.0", "gh secret set NAME",
    "gh issue close 12", "gh issue create --title t", "gh run rerun 123", "gh -R o/r variable set X",
    "dotnet nuget push pkg.nupkg --source feed", "dotnet nuget delete Pkg 1.0.0", "npm publish", "npm unpublish x@1",
    "npm --prefix libs/ui publish", "pnpm publish", "yarn npm publish", "npm dist-tag add x@1 latest",
    "docker push registry/api:1", "podman push img", "cdk deploy", "sam deploy", "serverless deploy",
    "timeout 60 oc apply -f a.yaml", "sh -c 'oc apply -f a.yaml'", "eval 'helm install x c'",
    "oc apply -f 'a.yaml",
]

ALLOWED = [
    "oc get pods", "oc get deploy api -o yaml", "oc describe pod api-0", "oc logs api-0 --tail=100", "oc whoami",
    "oc rollout status deploy/api", "oc rollout history deploy/api", "oc set env deploy/api --list",
    "oc apply -f a.yaml --dry-run=client", "kubectl apply -f a.yaml --dry-run=server", "kubectl diff -f a.yaml",
    "kubectl get events -n x", "oc adm top pods", "helm list", "helm template x c", "helm upgrade x c --dry-run",
    "helm status x", "terraform plan", "terraform init", "terraform validate", "terraform fmt -check",
    "terraform state list", "terraform state show x", "terraform workspace list", "terraform output",
    "aws lambda list-functions", "aws lambda get-function --function-name f", "aws dynamodb describe-table --table-name T",
    "aws dynamodb scan --table-name T --max-items 5", "aws dynamodb query --table-name T --key-condition-expression x",
    "aws logs start-query --log-group-name g --query-string q", "aws logs tail /aws/lambda/f --since 1h",
    "aws s3 ls s3://bucket", "aws s3 cp s3://bucket/a.txt a.txt", "aws sts get-caller-identity", "aws configure list",
    "aws ec2 run-instances --dry-run", "az pipelines runs list", "az pipelines show --name ci",
    "az boards work-item show --id 12", "az boards query --wiql q", "az repos pr list", "az repos pr create --title t",
    "az devops invoke --area git", "az account show", "gh pr create --fill", "gh pr merge 12", "gh issue view 12",
    "gh run list", "gh run view 123 --log", "gh release list", "gh api repos/o/r", "dotnet build", "dotnet nuget list source",
    "npm ci", "npm run build", "npm publish --dry-run", "npm pack", "npm dist-tag ls x", "docker build -t x .",
    "docker compose up -d db", "git push", "echo terraform destroy", "grep -r 'oc apply' docs", "cdk synth", "cdk diff",
]


class Assess(unittest.TestCase):
    def test_irreversible_commands_are_denied(self):
        for command in DENIED:
            got = gp.assess(command)
            self.assertEqual(got and got[0], "deny", command)

    def test_platform_changes_ask(self):
        for command in ASKED:
            got = gp.assess(command)
            self.assertEqual(got and got[0], "ask", command)

    def test_reads_dry_runs_and_other_guards_commands_pass(self):
        for command in ALLOWED:
            self.assertIsNone(gp.assess(command), command)

    def test_summary_keeps_verbs_and_drops_option_values(self):
        secret = "ab" + "c123" * 8
        got = gp.summary(f"aws ssm put-parameter --name /app/db --value {secret} && oc login --token={secret}")
        self.assertEqual(got, "aws ssm put-parameter")
        self.assertNotIn(secret, gp.summary(f"oc --token {secret} apply -f a.yaml"))
        self.assertEqual(gp.summary("helm upgrade api charts/api --set image.tag=2"), "helm upgrade api charts/api")
        self.assertEqual(gp.summary("gh secret set " + "DB_PASS" + "WORD"), "gh secret set …")


def git_repo(tmp, journal=True, cfg=None):
    os.makedirs(os.path.join(tmp, ".git"))
    os.makedirs(os.path.join(tmp, "docs", "ops"))
    if journal:
        with open(os.path.join(tmp, "docs", "ops", "journal.md"), "w", encoding="utf-8") as f:
            f.write("| When (UTC) | Who | Command |\n|---|---|---|\n")
    if cfg is not None:
        os.makedirs(os.path.join(tmp, ".claude"))
        with open(os.path.join(tmp, ".claude", "ai-kit.json"), "w", encoding="utf-8") as f:
            json.dump(cfg, f)


class Hook(unittest.TestCase):
    def run_hook(self, payload, *args):
        r = subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "guard_platform.py"), *args],
                           input=json.dumps(payload), capture_output=True, text=True, timeout=30)
        self.assertEqual(r.returncode, 0, r.stderr)
        return json.loads(r.stdout) if r.stdout.strip() else None

    def test_claude_format(self):
        out = self.run_hook({"tool_name": "Bash", "cwd": "/tmp", "tool_input": {"command": "terraform destroy"}})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "deny")
        out = self.run_hook({"tool_name": "Bash", "cwd": "/tmp", "tool_input": {"command": "oc apply -f a.yaml"}})
        self.assertEqual(out["hookSpecificOutput"]["permissionDecision"], "ask")
        self.assertIn("`oc apply`", out["hookSpecificOutput"]["permissionDecisionReason"])

    def test_copilot_format(self):
        out = self.run_hook({"toolName": "run_in_terminal", "cwd": "/tmp",
                             "toolArgs": json.dumps({"command": "az pipelines run --name ci"})})
        self.assertEqual(out["permissionDecision"], "ask")

    def test_reads_print_nothing(self):
        self.assertIsNone(self.run_hook({"tool_name": "Bash", "cwd": "/tmp", "tool_input": {"command": "oc get pods"}}))
        self.assertIsNone(self.run_hook({"tool_name": "Read", "cwd": "/tmp", "tool_input": {"file_path": "a"}}))

    def test_bad_input_asks(self):
        r = subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "guard_platform.py")], input="not json",
                           capture_output=True, text=True, timeout=30)
        self.assertEqual(json.loads(r.stdout)["hookSpecificOutput"]["permissionDecision"], "ask")


class Journal(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.cwd = self.tmp.name

    def tearDown(self):
        self.tmp.cleanup()

    def post(self, command, fmt="claude"):
        payload = ({"tool_name": "Bash", "hook_event_name": "PostToolUse", "cwd": self.cwd,
                    "tool_input": {"command": command}, "tool_response": {"stdout": "ok"}} if fmt == "claude" else
                   {"toolName": "bash", "cwd": self.cwd, "toolArgs": {"command": command}})
        r = subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "guard_platform.py"), "--journal"],
                           input=json.dumps(payload), capture_output=True, text=True, timeout=30)
        self.assertEqual((r.returncode, r.stdout), (0, ""), r.stderr)

    def lines(self):
        with open(os.path.join(self.cwd, "docs", "ops", "journal.md"), encoding="utf-8") as f:
            return f.read().splitlines()[2:]

    def test_changes_are_journalled_without_option_values(self):
        git_repo(self.cwd)
        value = "s3cr" + "etvalue42"
        self.post(f"oc apply -f deploy/api.yaml --token {value}")
        self.post("helm upgrade api charts/api", fmt="copilot")
        self.post("oc get pods")
        self.post("terraform destroy")
        lines = self.lines()
        self.assertEqual(len(lines), 2, lines)
        self.assertRegex(lines[0], r"^\| \d{4}-\d\d-\d\dT\d\d:\d\d:\d\dZ \| agent \| `oc apply` \|$")
        self.assertIn("`helm upgrade api charts/api`", lines[1])
        self.assertNotIn(value, "\n".join(lines))

    def test_no_journal_file_or_journal_off_writes_nothing(self):
        git_repo(self.cwd, journal=False)
        self.post("oc apply -f a.yaml")
        self.assertFalse(os.path.exists(os.path.join(self.cwd, "docs", "ops", "journal.md")))

    def test_journal_turned_off_in_config(self):
        git_repo(self.cwd, cfg={"journal": ""})
        self.post("oc apply -f a.yaml")
        self.assertEqual(self.lines(), [])


if __name__ == "__main__":
    unittest.main(verbosity=1)
