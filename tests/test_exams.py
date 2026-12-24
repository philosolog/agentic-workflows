"""Tests for scripts/exams.py. Run: python3 -m unittest discover -s tests"""

import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
EXAMS = ROOT / "scripts" / "exams.py"
ERROR_HEADER = ("date,course,exam,problem,class,original_model,real_model,missed_signal,"
                "root_concept,prevention,card,next_revisit,status\n")


def run(*args, cwd):
    return subprocess.run([sys.executable, str(EXAMS), *args], cwd=cwd,
                          capture_output=True, text=True)


class ExamsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        self.exam = self.dir / "exam"
        for sub in ("problems", "key", "answers"):
            (self.exam / sub).mkdir(parents=True)
        (self.exam / "problems" / "P1.md").write_text("Compute 2 + 2.\n")
        (self.exam / "key" / "P1.md").write_text("4. Scheme: 10 points for 4.\n")

    def tearDown(self):
        self.tmp.cleanup()

    def meta(self, rows: str):
        (self.exam / "meta.csv").write_text("problem,points,confidence,minutes\n" + rows)

    def grades(self, rows: str):
        (self.exam / "grades.csv").write_text("problem,grader,score,verdict,location\n" + rows)

    def answer(self, text: str):
        (self.exam / "answers" / "P1.md").write_text(text)

    def test_status_tracks_each_stage(self):
        self.meta("P1,10,,\n")
        out = run("status", "exam", cwd=self.dir)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("P1       statement=yes attempt=no confirmed=no key=yes grades=0", out.stdout)
        self.meta("P1,10,80,12\n")
        self.answer("The sum is 4.\nconfirmed: yes\n")
        out = run("status", "exam", cwd=self.dir)
        self.assertIn("attempt=yes confirmed=yes", out.stdout)

    def test_packet_is_blind_and_never_reads_confidence(self):
        self.meta("P1,10,95,3\n")
        self.answer("The sum is 4.\nconfirmed: yes\n")
        out = run("packet", "exam", "P1", "--out", "exam/packets/P1.md", cwd=self.dir)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        packet = (self.exam / "packets" / "P1.md").read_text()
        self.assertIn("You did not write the answer", packet)
        self.assertIn("Scheme: 10 points", packet)
        self.assertIn("The sum is 4.", packet)
        self.assertNotIn("95", packet)
        self.assertNotIn("confirmed", packet)

    def test_packet_refuses_unconfirmed_or_leaky_answers(self):
        self.answer("I think the sum is 4.\n")
        out = run("packet", "exam", "P1", cwd=self.dir)
        self.assertEqual(out.returncode, 1)
        self.assertIn("transcription not confirmed", out.stdout)
        self.assertIn("answers/P1.md:1: tells the grader how sure", out.stdout)
        self.assertNotIn("Compute 2 + 2", out.stdout)

    def test_packet_needs_a_key(self):
        (self.exam / "key" / "P1.md").unlink()
        self.answer("4\nconfirmed: yes\n")
        out = run("packet", "exam", "P1", cwd=self.dir)
        self.assertEqual(out.returncode, 2)
        self.assertIn("no file at", out.stderr)

    def test_tally_passes_when_graders_agree(self):
        self.meta("P1,10,90,5\nP2,10,40,9\n")
        self.grades("P1,g1,10,CORRECT,none\nP1,g2,10,CORRECT,none\nP1,g3,9,PARTIAL,line 2\n"
                    "P2,g1,10,CORRECT,none\nP2,g2,10,correct,none\nP2,g3,10,CORRECT,none\n")
        out = run("tally", "exam", cwd=self.dir)
        self.assertEqual(out.returncode, 0, out.stdout + out.stderr)
        self.assertIn("P1       10/10  graders 10,10,9  ok", out.stdout)
        self.assertIn("total    20/20", out.stdout)
        self.assertIn("P2       right but unsure (confidence 40)", out.stdout)
        self.assertIn("tally complete", out.stdout)

    def test_tally_flags_until_the_student_rules(self):
        self.meta("P1,10,90,5\n")
        self.grades("P1,g1,2,WRONG,line 1\nP1,g2,7,PARTIAL,line 3\nP1,g3,4,UNCLEAR,line 3\n")
        out = run("tally", "exam", cwd=self.dir)
        self.assertEqual(out.returncode, 1)
        self.assertIn("graders disagree by 5", out.stdout)
        self.assertIn("a grader marked it UNCLEAR", out.stdout)
        self.assertIn("below half credit", out.stdout)
        self.assertIn("tally incomplete: rule on P1", out.stdout)
        with (self.exam / "grades.csv").open("a") as fh:
            fh.write("P1,me,5,PARTIAL,line 3\n")
        out = run("tally", "exam", cwd=self.dir)
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertIn("P1       5/10  graders 2,7,4  your ruling", out.stdout)
        self.assertIn("P1       confident but wrong (confidence 90)", out.stdout)

    def test_tally_flags_too_few_graders_and_ungraded_problems(self):
        self.meta("P1,10,50,5\nP2,10,50,5\n")
        self.grades("P1,g1,10,CORRECT,none\n")
        out = run("tally", "exam", cwd=self.dir)
        self.assertEqual(out.returncode, 1)
        self.assertIn("only 1 grader(s)", out.stdout)
        self.assertIn("P2       -/10  graders -  FLAG no grader scores", out.stdout)

    def test_tally_rejects_bad_input(self):
        self.meta("P1,10,50,5\n")
        for rows, message in (("P9,g1,1,CORRECT,\n", "not in meta.csv"),
                              ("P1,g1,11,CORRECT,\n", "outside 0..10"),
                              ("P1,g1,x,CORRECT,\n", "is not a number"),
                              ("P1,g1,1,MAYBE,\n", "verdict 'MAYBE'")):
            self.grades(rows)
            out = run("tally", "exam", cwd=self.dir)
            self.assertEqual(out.returncode, 2, rows)
            self.assertIn(message, out.stderr)
        self.meta("P1,10,,\n")
        out = run("tally", "exam", cwd=self.dir)
        self.assertEqual(out.returncode, 2)
        self.assertIn("no confidence recorded", out.stderr)

    def test_calibration_reports_bins_and_brier(self):
        self.meta("P1,10,90,5\nP2,10,90,5\nP3,10,10,5\n")
        self.grades("P1,me,10,CORRECT,\nP2,me,4,PARTIAL,\nP3,me,0,WRONG,\n")
        out = run("calibration", "exam", cwd=self.dir)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn(" 80-100            2     90%          50%", out.stdout)
        # ((0.9-1)^2 + (0.9-0)^2 + (0.1-0)^2) / 3 = 0.2767
        self.assertIn("Brier score 0.277 over 3 problem(s)", out.stdout)

    def test_error_log_passes_and_lists_due_rows(self):
        log = self.dir / "errors.csv"
        log.write_text(ERROR_HEADER
                       + "2026-12-14,CS 177,2025 final,P1,concept,a,b,c,Bayes rule,d,"
                         "\"Reverse: given the posterior, find the prior\",2026-12-17,open\n"
                       + "2026-12-14,CS 177,2025 final,P2,slip,a,b,c,sign of log,d,,,open\n")
        out = run("errors", str(log), "--due", "2026-12-20", cwd=self.dir)
        self.assertEqual(out.returncode, 0, out.stdout)
        self.assertIn("due on or before 2026-12-20: 1", out.stdout)
        self.assertIn("2026-12-17  CS 177 2025 final P1: Bayes rule", out.stdout)
        self.assertIn("check passed (2 row(s))", out.stdout)

    def test_error_log_problems(self):
        log = self.dir / "errors.csv"
        log.write_text(ERROR_HEADER
                       + "2026-12-14,c,e,P1,knowledge,a,b,c,lemma,d,,,open\n"
                       + "14 Dec,c,e,P2,careless,a,b,c,,d,,,done\n"
                       + "2026-12-14,c,e,P3,concept,a,b,c,x,d,card,2026-12-01,open\n")
        out = run("errors", str(log), cwd=self.dir)
        self.assertEqual(out.returncode, 1)
        for message in ("knowledge error has no changed-problem card",
                        "knowledge error has no next_revisit date",
                        "date '14 Dec' is not a YYYY-MM-DD date",
                        "class 'careless'", "status 'done'", "no root_concept",
                        "next_revisit is before the date"):
            self.assertIn(message, out.stdout)
        out = run("errors", str(log), "--due", "soon", cwd=self.dir)
        self.assertEqual(out.returncode, 2)

    def test_packet_to_stdout_keeps_math_symbols(self):
        (self.exam / "problems" / "P1.md").write_text("Is \u222b f \u2264 1?\n", encoding="utf-8")
        self.answer("Yes.\nconfirmed: yes\n")
        out = subprocess.run([sys.executable, str(EXAMS), "packet", "exam", "P1"], cwd=self.dir, capture_output=True)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("\u222b f \u2264 1", out.stdout.decode("utf-8"))

    def test_leak_check_curly_apostrophe_and_statistics_terms(self):
        for text, code in (("I\u2019m sure it is 4.", 1), ("I am 95% confident.", 1),
                           ("My confidence level is high.", 1),
                           ("The 95% confidence interval is [1, 2].", 0),
                           ("At the 95% confidence level we reject.", 0)):
            (self.exam / "answers" / "P1.md").write_text(text + "\nconfirmed: yes\n", encoding="utf-8")
            self.assertEqual(run("packet", "exam", "P1", cwd=self.dir).returncode, code, text)

    def test_one_grader_cannot_count_twice(self):
        self.meta("P1,10,90,5\n")
        self.grades("P1,g1,10,CORRECT,\nP1,g1,10,CORRECT,\nP1,G1,10,CORRECT,\n")
        out = run("tally", "exam", cwd=self.dir)
        self.assertEqual(out.returncode, 2)
        self.assertIn("second row for grader", out.stderr)

    def test_calibration_leaves_out_unsettled_grades(self):
        self.meta("P1,10,90,5\nP2,10,90,5\n")
        self.grades("P1,g1,10,UNCLEAR,\nP1,g2,2,WRONG,\nP1,g3,10,CORRECT,\nP2,me,4,PARTIAL,\n")
        out = run("calibration", "exam", cwd=self.dir)
        self.assertEqual(out.returncode, 0, out.stderr)
        self.assertIn("left out 1 problem(s)", out.stdout)
        self.assertIn("Brier score 0.810 over 1 problem(s)", out.stdout)

    def test_meta_saved_by_excel_and_non_finite_points(self):
        (self.exam / "meta.csv").write_text("problem,points,confidence,minutes\nP1,10,90,5\n", encoding="utf-8-sig")
        self.assertEqual(run("status", "exam", cwd=self.dir).returncode, 0)
        self.meta("P1,nan,90,5\n")
        self.assertEqual(run("status", "exam", cwd=self.dir).returncode, 2)


if __name__ == "__main__":
    unittest.main()
