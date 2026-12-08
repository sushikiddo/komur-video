"""The guard must reject credentials without revealing them in diagnostics."""
import contextlib
import hashlib
import json
import os
import shutil
import stat
import subprocess
import sys
import unittest
import uuid
from pathlib import Path


GUARD = Path(__file__).resolve().parents[1] / "tools" / "secret_guard.py"


@contextlib.contextmanager
def temporary_repo():
    # mkdir's ordinary permissions also work in restricted Windows workspaces.
    folder = GUARD.parents[1] / "work" / ("guard-test-" + uuid.uuid4().hex)
    folder.mkdir(parents=True)
    def remove_readonly(function, path, error):
        Path(path).chmod(stat.S_IWRITE)
        function(path)
    try:
        yield folder
    finally:
        shutil.rmtree(folder, onexc=remove_readonly)


class SecretGuardTests(unittest.TestCase):
    def run_guard(self, repo, *args):
        return subprocess.run([sys.executable, str(GUARD), *args], cwd=repo,
                              capture_output=True, text=True)

    def git(self, repo, *args):
        return subprocess.run(["git", *args], cwd=repo, check=True,
                              capture_output=True)

    def test_staged_secret_rejected_and_never_printed(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            secret = "AIza" + "A1b2C3d4E5f6G7h8J9k0L1m2N3o4P5q6R7s"
            (repo / "config.py").write_text("API_" + "KEY = " + repr(secret) + "\n")
            self.git(repo, "add", "config.py")
            # An unstaged repair must not hide a credential already in the index.
            (repo / "config.py").write_text('API_KEY = os.getenv("API_KEY")\n')
            result = self.run_guard(repo, "--staged")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("config.py:1", result.stdout)
            self.assertNotIn(secret, result.stdout + result.stderr)

    def test_placeholders_and_environment_references_allowed(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            (repo / "sample.py").write_text(
                'API_KEY = os.getenv("API_KEY")\n'
                'token = process.env.TOKEN\n'
                'api_key = "your-api-key-here"\n'
                'password = "testdummy"\n'
                'API_KEY = ""\n'
            )
            self.git(repo, "add", "sample.py")
            result = self.run_guard(repo, "--staged")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_history_finds_deleted_secret(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            self.git(repo, "config", "user.name", "Guard test")
            self.git(repo, "config", "user.email", "test@example.invalid")
            secret = "ghp_" + "aB3cD4eF5gH6iJ7kL8mN9pQ0rS1tU2vW3xY4"
            (repo / "old.txt").write_text(secret)
            self.git(repo, "add", ".")
            self.git(repo, "commit", "-qm", "initial")
            first_commit = self.git(repo, "rev-parse", "HEAD").stdout.decode().strip()
            self.git(repo, "rm", "old.txt")
            self.git(repo, "commit", "-qm", "remove")
            result = self.run_guard(repo, "--history")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("old.txt:1", result.stdout)
            self.assertIn(first_commit[:12], result.stdout)
            self.assertNotIn(secret, result.stdout + result.stderr)

    def test_history_rejects_empty_env_even_with_shared_blob(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            self.git(repo, "config", "user.name", "Guard test")
            self.git(repo, "config", "user.email", "test@example.invalid")
            (repo / "empty.txt").write_text("")
            self.git(repo, "add", ".")
            self.git(repo, "commit", "-qm", "empty")
            (repo / ".env.production").write_text("")
            self.git(repo, "add", ".")
            self.git(repo, "commit", "-qm", "environment file")
            result = self.run_guard(repo, "--history")
            self.assertEqual(result.returncode, 1)
            self.assertIn(".env.production:1", result.stdout)

    def test_utf16_credentials_are_scanned(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            secret = "AIza" + "Y8r" * 12
            (repo / "config.txt").write_text(secret, encoding="utf-16")
            self.git(repo, "add", ".")
            result = self.run_guard(repo, "--staged")
            self.assertEqual(result.returncode, 1)
            self.assertNotIn(secret, result.stdout + result.stderr)

    def test_tracked_env_is_rejected_without_printing_content(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            (repo / ".env").write_text("SOMETHING=private-value\n")
            self.git(repo, "add", ".env")
            result = self.run_guard(repo, "--staged")
            self.assertEqual(result.returncode, 1)
            self.assertNotIn("private-value", result.stdout + result.stderr)

    def test_ignored_env_is_not_read(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            (repo / ".gitignore").write_text(".env\n")
            (repo / ".env").write_text('API_KEY="' + "sk-proj-" + "B7q" * 30 + '"\n')
            self.git(repo, "add", ".gitignore")
            result = self.run_guard(repo, "--tree")
            self.assertEqual(result.returncode, 0, result.stdout + result.stderr)

    def test_generic_quoted_credential_and_private_key_detected(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            secret = "R7x" * 12
            (repo / "config.json").write_text(json.dumps({"api_key": secret}) + "\n")
            (repo / "private.pem").write_text("-----BEGIN " + "PRIVATE KEY-----\n")
            self.git(repo, "add", ".")
            result = self.run_guard(repo, "--staged")
            self.assertEqual(result.returncode, 1)
            self.assertIn("config.json:1", result.stdout)
            self.assertIn("private.pem:1", result.stdout)
            self.assertNotIn(secret, result.stdout + result.stderr)

    def test_installed_hook_blocks_commit_without_leaking_value(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            self.git(repo, "config", "user.name", "Guard test")
            self.git(repo, "config", "user.email", "test@example.invalid")
            (repo / "tools").mkdir()
            shutil.copyfile(GUARD, repo / "tools" / GUARD.name)
            (repo / ".githooks").mkdir()
            hook = repo / ".githooks" / "pre-commit"
            shutil.copyfile(GUARD.parents[1] / ".githooks" / "pre-commit", hook)
            hook.chmod(0o755)
            self.git(repo, "config", "core.hooksPath", ".githooks")
            secret = "ghp_" + "R4u" * 12
            (repo / "config.txt").write_text(secret)
            self.git(repo, "add", "config.txt")
            result = subprocess.run(["git", "commit", "-qm", "should be blocked"],
                                    cwd=repo, capture_output=True, text=True)
            if os.name == "nt" and "couldn't create signal pipe, Win32 error 5" in result.stderr:
                self.skipTest("Windows sandbox blocks Git's sh signal pipe; CI exercises the installed hook")
            self.assertNotEqual(result.returncode, 0)
            self.assertIn("Secret guard", result.stdout + result.stderr)
            self.assertNotIn(secret, result.stdout + result.stderr)

    def test_allowlist_skips_matching_path_and_hash(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            self.git(repo, "config", "user.name", "Guard test")
            self.git(repo, "config", "user.email", "test@example.invalid")
            value = "FakeAllowlistedTestToken01"
            digest = hashlib.sha256(value.encode()).hexdigest()
            (repo / ".secret-guard-allow").write_text(
                "# Verified dummy test value\n"
                f"tests/sample.mjs {digest}\n",
                encoding="utf-8",
            )
            (repo / "tests").mkdir()
            (repo / "tests" / "sample.mjs").write_text(f'const token = "{value}";\n')
            self.git(repo, "add", ".")
            staged = self.run_guard(repo, "--staged")
            self.assertEqual(staged.returncode, 0, staged.stdout + staged.stderr)
            self.git(repo, "commit", "-qm", "add dummy test token")
            history = self.run_guard(repo, "--history")
            self.assertEqual(history.returncode, 0, history.stdout + history.stderr)

    def test_allowlist_does_not_skip_same_value_in_other_path(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            value = "FakeAllowlistedTestToken01"
            digest = hashlib.sha256(value.encode()).hexdigest()
            (repo / ".secret-guard-allow").write_text(
                f"tests/sample.mjs {digest}\n",
                encoding="utf-8",
            )
            (repo / "src").mkdir()
            (repo / "src" / "other.mjs").write_text(f'const token = "{value}";\n')
            self.git(repo, "add", ".")
            result = self.run_guard(repo, "--staged")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("src/other.mjs:1", result.stdout)
            self.assertNotIn(value, result.stdout + result.stderr)

    def test_missing_allowlist_preserves_finding(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            value = "FakeAllowlistedTestToken01"
            (repo / "tests").mkdir()
            (repo / "tests" / "sample.mjs").write_text(f'const token = "{value}";\n')
            self.git(repo, "add", ".")
            result = self.run_guard(repo, "--staged")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("tests/sample.mjs:1", result.stdout)
            self.assertIn("credential assignment", result.stdout)
            self.assertNotIn(value, result.stdout + result.stderr)

    def test_allowlist_never_skips_pattern_finding(self):
        with temporary_repo() as folder:
            repo = Path(folder)
            self.git(repo, "init", "-q")
            secret = "ghp_" + "aB3cD4eF5gH6iJ7kL8mN9pQ0rS1tU2vW3xY4"
            digest = hashlib.sha256(secret.encode()).hexdigest()
            (repo / ".secret-guard-allow").write_text(
                f"tests/sample.mjs {digest}\n",
                encoding="utf-8",
            )
            (repo / "tests").mkdir()
            name = "tok" + "en"
            (repo / "tests" / "sample.mjs").write_text(
                "const " + name + ' = "' + secret + '";\n'
            )
            self.git(repo, "add", ".")
            result = self.run_guard(repo, "--staged")
            self.assertEqual(result.returncode, 1, result.stdout + result.stderr)
            self.assertIn("tests/sample.mjs:1: GitHub token", result.stdout)
            self.assertNotIn(secret, result.stdout + result.stderr)


if __name__ == "__main__":
    unittest.main()
