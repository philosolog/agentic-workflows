"""Tests for scripts/trials.py. Run: python3 -m unittest discover -s tests"""

import hashlib
import importlib.util
import json
import os
import subprocess
import sys
import tempfile
import textwrap
import time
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
    full_env = dict(os.environ, **(env or {}))
    return subprocess.run([sys.executable, str(TRIALS), *args], cwd=cwd, capture_output=True,
                          text=True, env=full_env)


def load_module():
    spec = importlib.util.spec_from_file_location("trials_under_test", TRIALS)
    module = importlib.util.module_from_spec(spec)
    spec.loader.exec_module(module)
    return module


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
            (Path(tmp) / "uv.lock").write_bytes(b"lock\n")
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

    def make_plan(self, name, code, trials, **extra):
        path = self.dir / name / "plan.json"
        path.parent.mkdir()
        path.write_text(json.dumps({"command": [sys.executable, "-c", code], "trials": trials, **extra}))
        return path

    def records(self, plan):
        return {p.stem: json.loads(p.read_text()) for p in (plan.parent / "runs").glob("*.json")}

    def test_undecodable_output_does_not_stop_the_runner(self):
        code = "import sys; sys.stdout.buffer.write(b'\\x81\\x9d\\n{{\"a\": 1}}\\n')"
        plan = self.make_plan("bytes", code, [{"trial_id": "x", "seed": 0}, {"trial_id": "y", "seed": 1}])
        res = run("run", str(plan), cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        self.assertEqual([r["metrics"] for r in self.records(plan).values()], [{"a": 1}, {"a": 1}])

    def test_command_that_cannot_start_and_huge_metric_are_failed_trials(self):
        script = self.dir / "not-executable"
        script.write_text("text\n")
        plan = self.make_plan("start", "", [{"trial_id": "x", "seed": 0}], command=[str(script)])
        self.assertEqual(run("run", str(plan), cwd=self.dir).returncode, 1)
        self.assertEqual(self.records(plan)["x"]["status"], "failed")
        plan = self.make_plan("huge", "print('{{\"a\": 1' + '0' * 400 + '}}')", [{"trial_id": "x", "seed": 0}])
        self.assertEqual(run("run", str(plan), cwd=self.dir).returncode, 1)
        self.assertIn("non-finite", self.records(plan)["x"]["error"])

    def test_missing_cwd_is_refused_without_records(self):
        res = run("run", str(self.plan), "--cwd", "nowhere", cwd=self.dir)
        self.assertEqual(res.returncode, 2)
        self.assertFalse(self.runs.exists())

    def test_timeout_also_stops_child_processes(self):
        child = "import time; time.sleep(6); open('late.txt', 'w')"
        code = f"import subprocess, sys; subprocess.run([sys.executable, '-c', {child!r}])"
        plan = self.make_plan("tree", code, [{"trial_id": "x", "seed": 0}], timeout_s=1)
        started = time.monotonic()
        self.assertEqual(run("run", str(plan), cwd=self.dir).returncode, 1)
        self.assertLess(time.monotonic() - started, 5.5)
        self.assertIn("timeout after 1 s", self.records(plan)["x"]["error"])
        time.sleep(max(0, 8 - (time.monotonic() - started)))
        self.assertFalse((self.dir / "late.txt").exists())

    def test_descendants_from_a_process_listing(self):
        listing = "  1 0\n 10 1\n 11 10\n 12 11\n 13 1\nbad line here\n"
        self.assertEqual(sorted(load_module().descendants(listing, 10)), [11, 12])

    def test_ids_that_share_a_file_are_refused(self):
        plan = self.make_plan("case", "print('{{\"a\": 1}}')",
                              [{"trial_id": "m-A", "seed": 0}, {"trial_id": "m-a", "seed": 0}])
        res = run("run", str(plan), cwd=self.dir)
        if (plan.parent / "PLAN.JSON").exists():  # case-insensitive disk
            self.assertEqual(res.returncode, 2)
            self.assertIn("would share one record file", res.stderr)
            self.assertEqual(self.records(plan), {})
            self.assertFalse((plan.parent / "runs" / ".lock").exists())
        else:
            self.assertEqual(len(self.records(plan)), 2)

    def test_records_finished_before_the_lock_are_not_rerun(self):
        trials = load_module()
        real, seen = trials.classify, []

        def classify(plan, runs):
            result = real(plan, runs)
            if not seen:  # another runner finishes a trial between the scan and the lock
                seen.append(trials.run_trial(plan, plan["trials"][0], runs, self.dir))
            return result

        trials.classify = classify
        self.assertEqual(trials.main(["run", str(self.plan), "--cwd", str(self.dir)]), 2)
        self.assertEqual(self.calls(), ["n-10_s0"])

    def test_summary_with_optional_metric_and_parameter_named_like_a_statistic(self):
        code = "import os; print('{{\"a\": 5}}' if os.environ['AW_SEED'] == '0' else '{{\"a\": 7, \"b\": 2}}')"
        plan = self.make_plan("stats", code, [{"trial_id": "x", "seed": 0, "params": {"mean": 1}},
                                              {"trial_id": "y", "seed": 1, "params": {"mean": 2}}])
        self.assertEqual(run("run", str(plan), cwd=self.dir).returncode, 0)
        res = run("summary", str(plan), "--format", "json", cwd=self.dir)
        self.assertEqual(res.returncode, 0, res.stderr)
        rows = [(r["param.mean"], r["metric"], r["n_ok"], r["mean"]) for r in json.loads(res.stdout)]
        self.assertEqual(rows, [("1", "a", 1, 5.0), ("1", "b", 0, None), ("2", "a", 1, 7.0), ("2", "b", 1, 2.0)])

    def test_grid_handles_negative_values_and_keeps_a_good_plan(self):
        out = self.dir / "neg.json"
        args = ("grid", "--name", "n", "--command", '["x", "{v}"]', "--out", str(out))
        self.assertEqual(run(*args, "--param", "v=-1,1,2", "--seeds", "0", cwd=self.dir).returncode, 0)
        plan = json.loads(out.read_text())
        self.assertEqual([(t["trial_id"], t["params"]["v"]) for t in plan["trials"]],
                         [("v-1-v1_s0", -1), ("v-1-v2_s0", 1), ("v-2_s0", 2)])
        before = out.read_text()
        for bad in (("--param", "v=1,1", "--seeds", "0"), ("--param", "v=1", "--seeds", "0:x")):
            self.assertEqual(run(*args, "--force", *bad, cwd=self.dir).returncode, 2, bad)
            self.assertEqual(out.read_text(), before)

    def test_plan_with_bom_and_bad_braces(self):
        self.plan.write_text(self.plan.read_text(), encoding="utf-8-sig")
        self.assertEqual(run("status", str(self.plan), cwd=self.dir).returncode, 0)
        plan = self.make_plan("brace", "print({)", [{"trial_id": "x", "seed": 0}])
        res = run("status", str(plan), cwd=self.dir)
        self.assertEqual(res.returncode, 2)
        self.assertIn("plan error", res.stderr)


if __name__ == "__main__":
    unittest.main()
