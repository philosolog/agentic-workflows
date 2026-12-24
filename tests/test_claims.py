"""Tests for scripts/claims.py. Run: python3 -m unittest discover -s tests"""

import json
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
CLAIMS = ROOT / "scripts" / "claims.py"
HEADER = "id,claim,scope,evidence,check,status,notes\n"


def run(*args, cwd):
    return subprocess.run([sys.executable, str(CLAIMS), *args], cwd=cwd,
                          capture_output=True, text=True)


class ClaimsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "exp").mkdir()
        (self.dir / "exp" / "summary.md").write_text("| method | mean |\n")
        self.ledger = self.dir / "claims.csv"

    def tearDown(self):
        self.tmp.cleanup()

    def write(self, rows: str, doc: str | None = None):
        self.ledger.write_text(HEADER + rows)
        if doc is not None:
            (self.dir / "main.typ").write_text(doc)

    def test_valid_ledger_and_document_pass(self):
        self.write('C1,"Antithetic sampling lowers the error.",n=1000 and 10000,'
                   'exp/summary.md#row 2,mean error ratio 5.7 in summary,supported,\n'
                   "C2,A guess,,,,proposed,\n",
                   "Antithetic sampling lowers the error. // claim: C1\n")
        out = run("check", "claims.csv", "--doc", "main.typ", cwd=self.dir)
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertIn("check passed (0 warning(s))", out.stdout)

    def test_supported_claim_needs_evidence_and_check(self):
        self.write("C1,A finding,all n,,,supported,\n"
                   "C2,Another,all n,exp/missing.csv,ratio,supported,\n")
        out = run("check", "claims.csv", cwd=self.dir)
        self.assertEqual(out.returncode, 1)
        self.assertIn("C1 is supported but lists no evidence", out.stdout)
        self.assertIn("C1 is supported but says nothing in 'check'", out.stdout)
        self.assertIn("C2 evidence not found: exp/missing.csv", out.stdout)

    def test_duplicate_id_bad_id_and_bad_status(self):
        self.write("C1,A,,,,proposed,\nC1,B,,,,proposed,\n1x,C,,,,proposed,\nC3,D,,,,maybe,\n")
        out = run("check", "claims.csv", cwd=self.dir)
        self.assertEqual(out.returncode, 1)
        self.assertIn("duplicate claim id C1", out.stdout)
        self.assertIn("bad claim id '1x'", out.stdout)
        self.assertIn("C3 has status 'maybe'", out.stdout)

    def test_document_cites_unknown_or_unsupported_claims(self):
        self.write("C1,A guess,,,,proposed,\n",
                   "First. // claim: C1\nSecond. // claims: C1, C9\n")
        out = run("check", "claims.csv", "--doc", "main.typ", cwd=self.dir)
        self.assertEqual(out.returncode, 1)
        self.assertIn("main.typ:1: cites C1, whose status is proposed", out.stdout)
        self.assertIn("main.typ:2: cites C9, which is not in the ledger", out.stdout)

    def test_uncited_supported_claim_warns_and_fails_with_strict(self):
        self.write("C1,A finding,all n,exp/summary.md,ratio,supported,\n", "No citations here.\n")
        out = run("check", "claims.csv", "--doc", "main.typ", cwd=self.dir)
        self.assertEqual(out.returncode, 0)
        self.assertIn("WARNING", out.stdout)
        self.assertIn("not cited in any document", out.stdout)
        out = run("check", "claims.csv", "--doc", "main.typ", "--strict", cwd=self.dir)
        self.assertEqual(out.returncode, 1)

    def test_latex_citations_and_missing_scope_warning(self):
        self.write("C1,A finding,,exp/summary.md,ratio,supported,\n")
        (self.dir / "main.tex").write_text("A finding. % claim: C1\n")
        out = run("check", "claims.csv", "--doc", "main.tex", cwd=self.dir)
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertIn("C1 is supported but has no scope", out.stdout)

    def test_missing_document_is_a_problem(self):
        self.write("C1,A guess,,,,proposed,\n")
        out = run("check", "claims.csv", "--doc", "nope.typ", cwd=self.dir)
        self.assertEqual(out.returncode, 1)
        self.assertIn("document not found", out.stdout)

    def test_bad_columns_and_missing_ledger_exit_2(self):
        self.ledger.write_text("id,text\nC1,A\n")
        self.assertEqual(run("check", "claims.csv", cwd=self.dir).returncode, 2)
        self.assertEqual(run("check", "absent.csv", cwd=self.dir).returncode, 2)

    def test_status_counts(self):
        self.write("C1,A,s,exp/summary.md,r,supported,\nC2,B,,,,proposed,\nC3,C,,,,rejected,\n")
        out = run("status", "claims.csv", "--json", cwd=self.dir)
        self.assertEqual(out.returncode, 0)
        counts = json.loads(out.stdout)["counts"]
        self.assertEqual(counts, {"proposed": 1, "supported": 1, "rejected": 1, "unresolved": 0})

    def test_template_ledger_is_valid(self):
        out = run("check", str(ROOT / "templates" / "claim-ledger.csv"), cwd=self.dir)
        self.assertEqual(out.returncode, 0, out.stdout)

    def test_evidence_must_be_a_path_inside_the_project(self):
        project = self.dir / "project"
        project.mkdir()
        (self.dir / "outside.md").write_text("x\n")
        for evidence, message in (("../outside.md", "outside the project"),
                                  ((self.dir / "outside.md").as_posix(), "outside the project"),
                                  ("#table", "names no file"), (".", "names no file")):
            (project / "claims.csv").write_text(HEADER + f"C1,A,s,{evidence},r,supported,\n")
            out = run("check", "claims.csv", cwd=project)
            self.assertEqual(out.returncode, 1, evidence)
            self.assertIn(message, out.stdout)

    def test_semicolon_between_cited_claims(self):
        self.write("C1,A,s,exp/summary.md,r,supported,\nC2,B,,,,rejected,\n", "Text. // claims: C1; C2\n")
        out = run("check", "claims.csv", "--doc", "main.typ", cwd=self.dir)
        self.assertEqual(out.returncode, 1)
        self.assertIn("cites C2, whose status is rejected", out.stdout)

    def test_ledger_saved_by_excel(self):
        row = "C1,Caf\u00e9,s,exp/summary.md,r,supported,\n"
        self.ledger.write_text(HEADER + row, encoding="utf-8-sig")
        self.assertEqual(run("check", "claims.csv", cwd=self.dir).returncode, 0)
        self.ledger.write_text(HEADER + row, encoding="cp1252")
        out = run("check", "claims.csv", cwd=self.dir)
        self.assertEqual(out.returncode, 2)
        self.assertIn("not UTF-8", out.stderr)


if __name__ == "__main__":
    unittest.main()
