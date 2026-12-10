"""Tests for guard_secret_reads.py. Run: python3 -B -I plugin/hooks/test_guard_secret_reads.py"""
import json
import os
import subprocess
import sys
import unittest

HERE = os.path.dirname(os.path.abspath(__file__))
sys.path.insert(0, HERE)
import guard_secret_reads as gsr  # noqa: E402

BLOCKED = [
    "printenv", "env", "env | grep DB", "export -p", "declare -x", "set", "cat /proc/1/environ", "ps eww",
    "dotnet user-secrets list", "cat ~/.microsoft/usersecrets/abc/secrets.json",
    "security find-generic-password -s x -w", "git credential fill",
    "docker compose config", "docker inspect api", "podman exec api env", "kubectl exec api-0 -- printenv",
    "oc set env deploy/api --list",
    "oc get secret api -o yaml", "kubectl get secrets -o json", "oc get secret/api -o jsonpath='{.data.pw}'",
    "oc extract secret/api --to=-", "kubectl config view --raw", "oc whoami -t", "oc whoami --show-token",
    "aws configure get aws_secret_access_key", "aws configure export-credentials",
    "aws secretsmanager get-secret-value --secret-id x", "aws ssm get-parameter --name x --with-decryption",
    "aws sts get-session-token", "aws sts assume-role --role-arn x --role-session-name y",
    "aws ecr get-login-password", "aws codeartifact get-authorization-token --domain d",
    "az account get-access-token", "az keyvault secret show --vault-name v -n x", "az ad sp create-for-rbac",
    "gh auth token", "gh auth status --show-token",
    "terraform output -json", "terraform output -raw db_password", "terraform state pull", "terraform show -json",
    "cat ~/.aws/credentials", "Get-Content $env:USERPROFILE/.npmrc", "cat ~/.kube/config", "cat .env",
    "grep DB .env.local", "type .env",
    "Get-ChildItem env:", "gci env:", "dir env:", "[Environment]::GetEnvironmentVariables()",
    "echo $GITHUB_TOKEN", "echo ${DB_PASSWORD}", "printf '%s' $AZURE_DEVOPS_EXT_PAT",
    "Write-Host $env:NPM_TOKEN", "echo $ConnectionStrings__Default", "echo $AWS_SECRET_ACCESS_KEY",
    "ls && printenv", "bash -c 'env'",
]

ALLOWED = [
    "env | cut -d= -f1", "printenv | cut -d= -f1", "dotnet user-secrets list | cut -d= -f1",
    "dotnet user-secrets set Db:Password x", "env DOTNET_ENVIRONMENT=Test dotnet test", "echo $HOME $PATH $PWD",
    '[ -n "$GITHUB_TOKEN" ] && echo set', "oc describe secret api", "oc get secrets", "kubectl get pods -o wide",
    "oc get deploy api -o yaml", "aws configure get region", "aws ssm get-parameter --name /app/flag",
    "az account show", "gh auth status", "terraform output", "terraform show", "terraform plan",
    "cat .env.example", "cp .env.example .env", "cat web/.npmrc", "git status", "dotnet build",
    "docker compose up -d db", "Get-ChildItem src",
]


class Violation(unittest.TestCase):
    def test_value_printing_commands_are_blocked(self):
        for command in BLOCKED:
            self.assertIsNotNone(gsr.violation(command), command)

    def test_names_presence_and_ordinary_commands_pass(self):
        for command in ALLOWED:
            self.assertIsNone(gsr.violation(command), command)


class Hook(unittest.TestCase):
    def run_hook(self, payload):
        return subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "guard_secret_reads.py")],
                              input=json.dumps(payload), capture_output=True, text=True, timeout=30)

    def test_claude_bash_is_blocked_without_echoing_the_command(self):
        r = self.run_hook({"tool_name": "Bash", "cwd": "/tmp", "tool_input": {"command": "echo $MY_UNIQUE_TOKEN"}})
        self.assertEqual(r.returncode, 2)
        self.assertNotIn("MY_UNIQUE_TOKEN", r.stderr)

    def test_copilot_powershell_is_normalised(self):
        r = self.run_hook({"toolName": "powershell", "cwd": "/tmp", "toolArgs": {"command": "gci env:"}})
        self.assertEqual(r.returncode, 2)

    def test_other_tools_and_bad_input_pass(self):
        self.assertEqual(self.run_hook({"tool_name": "Read", "tool_input": {"file_path": ".env"}}).returncode, 0)
        bad = subprocess.run([sys.executable, "-B", "-I", os.path.join(HERE, "guard_secret_reads.py")],
                             input="not json", capture_output=True, text=True, timeout=30)
        self.assertEqual(bad.returncode, 0)


if __name__ == "__main__":
    unittest.main(verbosity=1)
