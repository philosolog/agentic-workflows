"""Tests for scripts/checkpoint.py. Run: python3 -m unittest discover -s tests"""

import json
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CHECKPOINT = ROOT / "scripts" / "checkpoint.py"


def git(repo, *args):
    subprocess.run(["git", "-C", str(repo), "-c", "user.name=test", "-c",
                    "user.email=test@example.invalid", *args], check=True, capture_output=True)


def report(repo, *extra):
    res = subprocess.run([sys.executable, str(CHECKPOINT), "--repo", str(repo), *extra],
                         capture_output=True, text=True)
    return res


class CheckpointTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "repo"
        self.repo.mkdir()
        git(self.repo, "init", "-q")
        (self.repo / "tracked.py").write_text("x = 1\n")
        git(self.repo, "add", "tracked.py")
        git(self.repo, "commit", "-qm", "init")

    def tearDown(self):
        self.tmp.cleanup()

    def test_reports_modified_and_untracked(self):
        (self.repo / "tracked.py").write_text("x = 2\n")
        (self.repo / "notes").mkdir()
        (self.repo / "notes" / "new.md").write_text("hello\n")
        res = report(self.repo, "--json")
        self.assertEqual(res.returncode, 0, res.stderr)
        r = json.loads(res.stdout)
        self.assertEqual(r["unstaged"], [{"path": "tracked.py", "kind": "modified"}])
        self.assertEqual(r["untracked"], [{"path": "notes/new.md"}])
        self.assertEqual(r["ready_after_review"], ["notes/new.md", "tracked.py"])
        md = report(self.repo).stdout
        self.assertIn("`tracked.py`: modified", md)
        self.assertIn("`notes/new.md`", md)

    def test_flags_credentials_and_artifacts_without_printing_values(self):
        secret = "ghp_" + "a" * 36
        # Built in pieces so this test file does not itself look like a hard-coded secret.
        (self.repo / "config.py").write_text("TOKEN" + " = " + repr(secret) + "\n")
        (self.repo / ".env").write_text("A=1\n")
        (self.repo / "__pycache__").mkdir()
        (self.repo / "__pycache__" / "m.cpython-313.pyc").write_bytes(b"\0\1")
        res = report(self.repo, "--json")
        r = json.loads(res.stdout)
        self.assertEqual(set(r["flagged"]), {"config.py", ".env", "__pycache__/m.cpython-313.pyc"})
        self.assertEqual(r["ready_after_review"], [])
        self.assertNotIn(secret, res.stdout)
        self.assertNotIn(secret, report(self.repo).stdout)

    def test_staged_rename_and_clean_tree(self):
        r = json.loads(report(self.repo, "--json").stdout)
        self.assertTrue(r["clean"])
        git(self.repo, "mv", "tracked.py", "moved.py")
        r = json.loads(report(self.repo, "--json").stdout)
        self.assertEqual(r["staged"], [{"path": "moved.py", "kind": "renamed", "from": "tracked.py"}])
        self.assertEqual(r["ready_after_review"], ["moved.py", "tracked.py"])

    def test_report_is_read_only(self):
        (self.repo / "tracked.py").write_text("x = 3\n")
        (self.repo / "u.txt").write_text("u\n")
        before = subprocess.run(["git", "-C", str(self.repo), "status", "--porcelain"],
                                capture_output=True, text=True).stdout
        report(self.repo)
        after = subprocess.run(["git", "-C", str(self.repo), "status", "--porcelain"],
                               capture_output=True, text=True).stdout
        self.assertEqual(before, after)

    def test_redacts_remote_credentials(self):
        git(self.repo, "remote", "add", "origin", "https://user:pw@example.invalid/r.git")
        out = report(self.repo).stdout
        self.assertIn("<redacted>@example.invalid", out)
        self.assertNotIn("user:pw", out)

    def test_markdown_folds_large_directories(self):
        (self.repo / "runs").mkdir()
        for i in range(12):
            (self.repo / "runs" / f"t{i}.json").write_text("{}\n")
        (self.repo / "record.md").write_text("r\n")
        md = report(self.repo).stdout
        self.assertIn("`runs/` (12 files)", md)
        self.assertIn("`record.md`", md)
        self.assertNotIn("t11.json", md)
        self.assertIn("t11.json", report(self.repo, "--full").stdout)
        self.assertEqual(len(json.loads(report(self.repo, "--json").stdout)["untracked"]), 13)

    def test_not_a_repo(self):
        res = report(Path(self.tmp.name))
        self.assertEqual(res.returncode, 2)

    def test_scans_staged_version_and_awkward_files(self):
        secret = "ghp_" + "a" * 36
        (self.repo / "staged.txt").write_text(secret)
        git(self.repo, "add", "staged.txt")
        (self.repo / "staged.txt").write_text("clean\n")
        (self.repo / "gone.txt").write_text(secret)
        git(self.repo, "add", "gone.txt")
        (self.repo / "gone.txt").unlink()
        (self.repo / "cl\u00e9.txt").write_text(secret)
        (self.repo / "utf16.txt").write_text(secret, encoding="utf-16")
        (self.repo / "long.txt").write_text("x\n" * 600_000 + secret)
        res = report(self.repo, "--json")
        flagged = json.loads(res.stdout)["flagged"]
        self.assertEqual(set(flagged), {"staged.txt", "gone.txt", "cl\u00e9.txt", "utf16.txt", "long.txt"})
        self.assertIn("of the staged version", flagged["staged.txt"][0])
        self.assertNotIn(secret, res.stdout)
        self.assertEqual(report(self.repo).returncode, 0)

    def test_more_credential_shapes(self):
        # Built in pieces so this test file does not itself look like it holds secrets.
        value = "z" * 12
        texts = {"a.py": "DB_PASS" + f"WORD = '{value}'", "b.json": '{"pass' + f'word": "{value}"' + "}",
                 "c.py": "AWS_SEC" + f"RET_ACCESS_KEY = '{value}'", "d.sh": "export API_TO" + f"KEN={value}",
                 "e.txt": "AS" + "IA" + "A" * 16, "f.txt": "-----BEGIN PGP PRIVATE " + "KEY BLOCK-----",
                 "g.txt": "postgres://user" + f":{value}@example.invalid/db", "prod.env": "A=1"}
        for name, text in texts.items():
            (self.repo / name).write_text(text + "\n")
        (self.repo / "fine.py").write_text("token = get_token()\ntokenizer = 'bert-base-uncased'\n"
                                           "url = 'https://example.invalid:8080/a@b'\n")
        res = report(self.repo, "--json")
        r = json.loads(res.stdout)
        self.assertEqual(set(r["flagged"]), set(texts))
        self.assertEqual(r["ready_after_review"], ["fine.py"])
        self.assertNotIn(value, res.stdout)

    def test_report_leaves_the_index_file_alone(self):
        os.utime(self.repo / "tracked.py", (1_000_000_000, 1_000_000_000))  # makes `git status` want a refresh
        index = self.repo / ".git" / "index"
        before = index.read_bytes()
        self.assertEqual(report(self.repo).returncode, 0)
        self.assertEqual(index.read_bytes(), before)

    def test_redacts_a_password_that_contains_an_at_sign(self):
        git(self.repo, "remote", "add", "origin", "https://user:p@ss@example.invalid/r.git")
        self.assertIn("https://<redacted>@example.invalid", report(self.repo).stdout)


if __name__ == "__main__":
    unittest.main()
