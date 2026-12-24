"""Tests for scripts/package_openai.py. Run: python3 -m unittest discover -s tests"""

import hashlib
import os
import re
import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from zipfile import ZipFile

ROOT = Path(__file__).resolve().parents[1]
PARTS = (".claude", ".claude-plugin", "workflows", "references", "templates", "scripts")


class PackageTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.repo = Path(self.tmp.name) / "playbook"
        for part in PARTS:
            shutil.copytree(ROOT / part, self.repo / part, ignore=shutil.ignore_patterns("__pycache__"))
        self.out = self.repo / ".openai-package"

    def tearDown(self):
        self.tmp.cleanup()

    def git(self, *args):
        subprocess.run(["git", "-C", str(self.repo), *args], check=True, capture_output=True)

    def build(self):
        return subprocess.run([sys.executable, str(self.repo / "scripts" / "package_openai.py")],
                              capture_output=True, text=True)

    def names(self):
        with ZipFile(self.out / "agentic-workflows.zip") as bundle:
            return bundle.namelist()

    def test_untracked_files_are_left_out(self):
        self.git("init", "-q")
        self.git("add", "-A")
        (self.repo / "templates" / "my-grades.csv").write_text("private\n")
        (self.repo / "workflows" / "draft.md").write_text("private\n")
        res = self.build()
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertIn("skipped templates/my-grades.csv", res.stderr)
        self.assertIn("skills/uv/SKILL.md", self.names())
        self.assertFalse([n for n in self.names() if "my-grades" in n or "draft" in n])

    def test_links_out_of_the_repository_are_refused(self):
        outside = Path(self.tmp.name) / "outside"
        shutil.move(self.repo / "references", outside)
        try:
            if os.name == "nt":  # a junction needs no administrator rights
                import _winapi
                _winapi.CreateJunction(str(outside), str(self.repo / "references"))
            else:
                (self.repo / "references").symlink_to(outside, target_is_directory=True)
        except OSError as exc:
            self.skipTest(f"cannot create a link: {exc}")
        res = self.build()
        self.assertNotEqual(res.returncode, 0)
        self.assertIn("links to a file outside", res.stderr)
        self.assertFalse(self.out.exists())

    def test_crlf_checkout_still_matches_the_printed_hashes(self):
        helper = self.repo / "scripts" / "claims.py"
        helper.write_bytes(helper.read_bytes().replace(b"\r\n", b"\n").replace(b"\n", b"\r\n"))
        self.assertEqual(self.build().returncode, 0)
        skill = self.out / "agentic-workflows" / "skills" / "uv"
        fenced = (skill / "claims.py.md").read_bytes()
        self.assertNotIn(b"\r", fenced)
        source = fenced.removeprefix(b"````python\n").removesuffix(b"````\n")
        listed = re.search(r"claims\.py\.md\) \(SHA-256: `(\w+)`", (skill / "python-helpers.md").read_text())
        self.assertEqual(hashlib.sha256(source).hexdigest(), listed.group(1))

    def test_rebuild_drops_removed_workflows(self):
        self.assertEqual(self.build().returncode, 0)
        (self.repo / "workflows" / "tmux.md").unlink()
        self.assertEqual(self.build().returncode, 0)
        self.assertFalse((self.out / "agentic-workflows" / "skills" / "tmux").exists())
        self.assertFalse((self.out / "skills" / "tmux.zip").exists())
        self.assertTrue((self.out / "skills" / "uv.zip").exists())

    def test_policy_uses_only_the_documented_key(self):
        # Codex drops the whole policy, and so allows implicit invocation, on a value it does not know.
        self.assertEqual(self.build().returncode, 0)
        policy = self.out / "agentic-workflows" / "skills" / "uv" / "agents" / "openai.yaml"
        self.assertEqual(policy.read_text(), "policy:\n  allow_implicit_invocation: false\n")


if __name__ == "__main__":
    unittest.main()
