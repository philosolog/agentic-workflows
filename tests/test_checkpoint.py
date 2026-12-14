"""Tests for scripts/checkpoint.py. Run: python3 -m unittest discover -s tests"""

import json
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


if __name__ == "__main__":
    unittest.main()
