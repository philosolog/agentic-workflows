"""Tests for scripts/trials.py. Run: python3 -m unittest discover -s tests"""

import hashlib
import json
import subprocess
import sys
import tempfile
import textwrap
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
TRIALS = ROOT / "scripts" / "trials.py"

# A tiny synthetic experiment: mean of n uniform draws, reported as absolute error from 0.5.
# Writes a marker file per call so tests can count executions.
EXP = textwrap.dedent("""
    import json, os, random, sys
    n, seed = int(sys.argv[1]), int(sys.argv[2])
    calls = os.path.join(os.environ["AW_RUNS_DIR"], "..", "calls.txt")
    with open(calls, "a") as fh:
        fh.write(os.environ["AW_TRIAL_ID"] + "\\n")
    if os.environ.get("FAIL_ON") == os.environ["AW_TRIAL_ID"]:
        sys.exit(3)
    rng = random.Random(seed)
    mean = sum(rng.random() for _ in range(n)) / n
    print(json.dumps({"abs_error": abs(mean - 0.5), "n": n}))
""")


def run(*args, cwd, env=None):
    import os
    full_env = dict(os.environ, **(env or {}))
    return subprocess.run([sys.executable, str(TRIALS), *args], cwd=cwd, capture_output=True,
                          text=True, env=full_env)


def sha(path: Path) -> str:
    return hashlib.sha256(path.read_bytes()).hexdigest()


class TrialsTest(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.dir = Path(self.tmp.name)
        (self.dir / "exp.py").write_text(EXP)
        self.plan = self.dir / "exp1" / "plan.json"
        cmd = json.dumps([sys.executable, "exp.py", "{n}", "{seed}"])
        res = run("grid", "--name", "t", "--command", cmd, "--param", "n=10,100",
                  "--seeds", "0:2", "--expect", "abs_error", "--out", str(self.plan), cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.runs = self.plan.parent / "runs"

    def tearDown(self):
        self.tmp.cleanup()

    def calls(self):
        path = self.plan.parent / "calls.txt"
        return path.read_text().split() if path.exists() else []

    def test_grid_writes_valid_plan(self):
        plan = json.loads(self.plan.read_text())
        self.assertEqual(len(plan["trials"]), 4)
        self.assertEqual(plan["trials"][0], {"trial_id": "n-10_s0", "seed": 0, "params": {"n": 10}})

    def test_full_run_check_summary(self):
        res = run("run", str(self.plan), cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(run("check", str(self.plan), "--complete", cwd=self.dir).returncode, 0)
        rec = json.loads((self.runs / "n-10_s0.json").read_text())
        self.assertEqual(rec["status"], "ok")
        self.assertIn("abs_error", rec["metrics"])
        self.assertTrue((self.runs / "n-10_s0.log").is_file())
        summ = run("summary", str(self.plan), "--metric", "abs_error", "--format", "json", cwd=self.dir)
        table = json.loads(summ.stdout)
        self.assertEqual([row["n"] for row in table], ["10", "100"])
        self.assertTrue(all(row["n_ok"] == 2 for row in table))
        csv_out = run("export", str(self.plan), cwd=self.dir).stdout.splitlines()
        self.assertEqual(len(csv_out), 5)

    def test_resume_keeps_completed_and_runs_pending(self):
        res = run("run", str(self.plan), "--max-trials", "1", cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        done = self.runs / "n-10_s0.json"
        before = (sha(done), done.stat().st_mtime_ns)
        status = json.loads(run("status", str(self.plan), "--json", cwd=self.dir).stdout)
        self.assertEqual(status["counts"]["ok"], 1)
        self.assertEqual(status["counts"]["pending"], 3)
        res = run("run", str(self.plan), cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual((sha(done), done.stat().st_mtime_ns), before)
        self.assertEqual(self.calls().count("n-10_s0"), 1)
        self.assertEqual(len(self.calls()), 4)
        self.assertEqual(run("check", str(self.plan), "--complete", cwd=self.dir).returncode, 0)

    def test_failure_recorded_and_not_retried_by_default(self):
        res = run("run", str(self.plan), cwd=self.dir, env={"FAIL_ON": "n-100_s1"})
        self.assertEqual(res.returncode, 1)
        rec = json.loads((self.runs / "n-100_s1.json").read_text())
        self.assertEqual((rec["status"], rec["error"]), ("failed", "exit code 3"))
        self.assertEqual(run("check", str(self.plan), cwd=self.dir).returncode, 0)
        self.assertEqual(run("check", str(self.plan), "--complete", cwd=self.dir).returncode, 1)
        run("run", str(self.plan), cwd=self.dir)
        self.assertEqual(self.calls().count("n-100_s1"), 1)
        res = run("run", str(self.plan), "--retry-failed", cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual(self.calls().count("n-100_s1"), 2)
        self.assertEqual(run("check", str(self.plan), "--complete", cwd=self.dir).returncode, 0)

    def test_changed_plan_is_refused(self):
        run("run", str(self.plan), "--max-trials", "1", cwd=self.dir)
        plan = json.loads(self.plan.read_text())
        plan["trials"][0]["params"]["n"] = 11
        self.plan.write_text(json.dumps(plan))
        res = run("run", str(self.plan), cwd=self.dir)
        self.assertEqual(res.returncode, 2)
        self.assertIn("stale", res.stderr)
        self.assertEqual(len(self.calls()), 1)

    def test_non_finite_and_missing_metrics_fail(self):
        bad = self.dir / "bad.py"
        bad.write_text("import sys\nprint('{\"abs_error\": NaN}' if sys.argv[1] == '0' else '{\"other\": 1}')\n")
        plan = self.dir / "bad" / "plan.json"
        run("grid", "--name", "bad", "--command", json.dumps([sys.executable, "bad.py", "{seed}"]),
            "--seeds", "0,1", "--expect", "abs_error", "--out", str(plan), cwd=self.dir)
        self.assertEqual(run("run", str(plan), cwd=self.dir).returncode, 1)
        errors = [json.loads((plan.parent / "runs" / f"s{i}.json").read_text())["error"] for i in (0, 1)]
        self.assertIn("non-finite", errors[0])
        self.assertIn("missing expected metric", errors[1])

    def test_lock_blocks_second_runner(self):
        self.runs.mkdir(parents=True)
        (self.runs / ".lock").write_text("123\n")
        res = run("run", str(self.plan), cwd=self.dir)
        self.assertEqual(res.returncode, 2)
        self.assertEqual(self.calls(), [])

    def test_grid_splits_comma_separated_metrics(self):
        plan = self.dir / "multi" / "plan.json"
        run("grid", "--name", "m", "--command", json.dumps(["true"]), "--seeds", "0",
            "--expect", "a,b", "--expect", "c", "--out", str(plan), cwd=self.dir)
        self.assertEqual(json.loads(plan.read_text())["expected_metrics"], ["a", "b", "c"])

    def test_unknown_placeholder_is_a_plan_error(self):
        plan = json.loads(self.plan.read_text())
        plan["command"].append("{missing}")
        self.plan.write_text(json.dumps(plan))
        res = run("status", str(self.plan), cwd=self.dir)
        self.assertEqual(res.returncode, 2)
        self.assertIn("unknown placeholder", res.stderr)


    def test_env_snapshot_records_interpreter_and_missing_packages(self):
        with tempfile.TemporaryDirectory() as tmp:
            out = Path(tmp) / "environment.json"
            (Path(tmp) / "uv.lock").write_text("lock\n")
            proc = subprocess.run([sys.executable, str(TRIALS), "env", "--package",
                                   "aw-no-such-package,pip", "--tool", "aw-no-such-tool",
                                   "--cwd", tmp, "--out", str(out)],
                                  capture_output=True, text=True)
            self.assertEqual(proc.returncode, 0, proc.stderr)
            snap = json.loads(out.read_text())
            for key in ("created_at", "python", "platform", "packages", "tools", "thread_env",
                        "lockfiles", "revision"):
                self.assertIn(key, snap)
            self.assertEqual(snap["python"]["version"], sys.version.split()[0])
            self.assertIsNone(snap["packages"]["aw-no-such-package"])
            self.assertIsNone(snap["tools"]["aw-no-such-tool"])
            self.assertEqual(snap["lockfiles"]["uv.lock"],
                             "sha256:" + hashlib.sha256(b"lock\n").hexdigest())
            self.assertIn("not installed", proc.stderr)


if __name__ == "__main__":
    unittest.main()
