#!/usr/bin/env python3
"""Plan, run, resume, check, and summarize numerical trials.

Standard library only. The run protocol this script implements is described in
references/run-protocol.md. Run it from the target project's root, for example:

    python3 <agentic-workflows>/scripts/trials.py status experiments/<id>/plan.json

Subcommands: grid, run, status, check, export, summary, env.
"""

from __future__ import annotations

import argparse
import csv
import datetime as dt
import hashlib
import io
import json
import locale
import math
import os
import re
import signal
import statistics
import string
import subprocess
import sys
import time
from pathlib import Path

RECORD_VERSION = 1
ID_RE = re.compile(r"^[A-Za-z0-9][A-Za-z0-9._-]*$")
RESERVED_FIELDS = {"trial_id", "seed"}
STATES = ("ok", "failed", "pending", "stale", "corrupt")


class PlanError(Exception):
    """The plan file is malformed or inconsistent."""


# ---------------------------------------------------------------- plan

def load_plan(path: Path) -> dict:
    try:
        plan = json.loads(Path(path).read_text(encoding="utf-8-sig"))
    except FileNotFoundError:
        raise PlanError(f"plan not found: {path}") from None
    except json.JSONDecodeError as exc:
        raise PlanError(f"plan is not valid JSON: {path}: {exc}") from None
    return validate_plan(plan)


def validate_plan(plan) -> dict:
    if not isinstance(plan, dict):
        raise PlanError("plan must be a JSON object")
    command = plan.get("command")
    if not (isinstance(command, list) and command and all(isinstance(a, str) for a in command)):
        raise PlanError('plan "command" must be a non-empty list of strings (argv, no shell)')
    expected = plan.setdefault("expected_metrics", [])
    if not (isinstance(expected, list) and all(isinstance(m, str) for m in expected)):
        raise PlanError('plan "expected_metrics" must be a list of strings')
    if any("," in m or not m.strip() for m in expected):
        raise PlanError('plan "expected_metrics" entries must be single, non-empty metric names')
    timeout = plan.get("timeout_s")
    if timeout is not None and not (isinstance(timeout, (int, float)) and timeout > 0):
        raise PlanError('plan "timeout_s" must be a positive number')
    trials = plan.get("trials")
    if not (isinstance(trials, list) and trials):
        raise PlanError('plan "trials" must be a non-empty list')
    seen = set()
    for i, trial in enumerate(trials):
        if not isinstance(trial, dict):
            raise PlanError(f"trial #{i} must be an object")
        tid = trial.get("trial_id")
        if not (isinstance(tid, str) and ID_RE.match(tid)):
            raise PlanError(f"trial #{i}: trial_id must match {ID_RE.pattern}")
        if tid in seen:
            raise PlanError(f"duplicate trial_id: {tid}")
        seen.add(tid)
        if not isinstance(trial.get("seed"), int) or isinstance(trial.get("seed"), bool):
            raise PlanError(f"trial {tid}: seed must be an integer")
        params = trial.setdefault("params", {})
        if not isinstance(params, dict):
            raise PlanError(f"trial {tid}: params must be an object")
        clash = RESERVED_FIELDS & params.keys()
        if clash:
            raise PlanError(f"trial {tid}: params may not use reserved names {sorted(clash)}")
        expand_command(plan, trial)  # fail early on unknown placeholders
    return plan


def _fmt_value(value) -> str:
    if isinstance(value, (dict, list)):
        return json.dumps(value, sort_keys=True)
    return str(value)


def expand_command(plan: dict, trial: dict) -> list[str]:
    fields = {k: _fmt_value(v) for k, v in trial.get("params", {}).items()}
    fields["trial_id"] = trial["trial_id"]
    fields["seed"] = str(trial["seed"])
    argv = []
    for arg in plan["command"]:
        try:
            names = [name for _, name, _, _ in string.Formatter().parse(arg) if name]
            missing = [n for n in names if n not in fields]
            if missing:
                raise PlanError(f"trial {trial['trial_id']}: command uses unknown placeholder(s) {missing}")
            argv.append(arg.format_map(fields))
        except (ValueError, LookupError, AttributeError, TypeError) as exc:
            raise PlanError(f"trial {trial['trial_id']}: bad placeholder in {arg!r}: {exc} "
                            "(write a literal brace as {{ or }})") from None
    return argv


def fingerprint(plan: dict, trial: dict) -> str:
    payload = {
        "trial_id": trial["trial_id"],
        "seed": trial["seed"],
        "params": trial.get("params", {}),
        "command": expand_command(plan, trial),
        "expected_metrics": sorted(plan.get("expected_metrics", [])),
    }
    blob = json.dumps(payload, sort_keys=True, separators=(",", ":")).encode()
    return hashlib.sha256(blob).hexdigest()


# ---------------------------------------------------------------- records

def record_path(runs: Path, trial_id: str) -> Path:
    return runs / f"{trial_id}.json"


def is_finite_number(value) -> bool:
    try:
        return isinstance(value, (int, float)) and not isinstance(value, bool) and math.isfinite(value)
    except OverflowError:  # an integer too large for a float
        return False


def classify(plan: dict, runs: Path) -> tuple[dict, dict, list]:
    """Return (state by trial_id, record by trial_id, orphan record names)."""
    states, records = {}, {}
    for trial in plan["trials"]:
        tid = trial["trial_id"]
        path = record_path(runs, tid)
        if not path.exists():
            states[tid] = "pending"
            continue
        try:
            rec = json.loads(path.read_text(encoding="utf-8"))
            if not isinstance(rec, dict) or rec.get("trial_id") != tid:
                raise ValueError("trial_id mismatch")
        except (ValueError, OSError):
            states[tid] = "corrupt"
            continue
        records[tid] = rec
        if rec.get("fingerprint") != fingerprint(plan, trial):
            states[tid] = "stale"
        elif rec.get("status") == "ok":
            states[tid] = "ok"
        elif rec.get("status") == "failed":
            states[tid] = "failed"
        else:
            states[tid] = "corrupt"
    planned = {t["trial_id"] for t in plan["trials"]}
    orphans = []
    if runs.is_dir():
        for path in sorted(runs.glob("*.json")):
            if path.stem not in planned:
                orphans.append(path.name)
    return states, records, orphans


def git_revision(cwd: Path):
    try:
        commit = subprocess.run(["git", "-C", str(cwd), "rev-parse", "HEAD"],
                                capture_output=True, text=True, check=True).stdout.strip()
        dirty = subprocess.run(["git", "-C", str(cwd), "status", "--porcelain", "--untracked-files=no"],
                               capture_output=True, text=True, check=True).stdout.strip() != ""
        return {"commit": commit, "dirty_tracked_files": dirty}
    except (OSError, subprocess.CalledProcessError):
        return None


def now_utc() -> str:
    return dt.datetime.now(dt.timezone.utc).isoformat(timespec="seconds")


def atomic_write_json(path: Path, data: dict) -> None:
    tmp = path.with_name(f".{path.name}.tmp-{os.getpid()}")
    with open(tmp, "w", encoding="utf-8") as fh:
        json.dump(data, fh, indent=2, sort_keys=True)
        fh.write("\n")
        fh.flush()
        os.fsync(fh.fileno())
    os.replace(tmp, path)


def parse_metrics(stdout: str, expected: list[str]):
    """Return (metrics, error). Metrics are the JSON object on the last non-empty stdout line."""
    lines = [ln for ln in stdout.splitlines() if ln.strip()]
    if not lines:
        return {}, "no output: expected a JSON object of metrics on the last stdout line"
    try:
        metrics = json.loads(lines[-1])
    except json.JSONDecodeError:
        return {}, "last stdout line is not JSON"
    if not isinstance(metrics, dict):
        return {}, "last stdout line is not a JSON object"
    bad = sorted(k for k, v in metrics.items() if not is_finite_number(v))
    if bad:
        return metrics, f"non-finite or non-numeric metric(s): {bad}"
    missing = sorted(set(expected) - metrics.keys())
    if missing:
        return metrics, f"missing expected metric(s): {missing}"
    return metrics, None


def decode_output(data: bytes | None) -> str:
    """Decode trial output without ever failing: UTF-8 first, then the locale's encoding."""
    data = data or b""
    try:
        text = data.decode("utf-8")
    except UnicodeDecodeError:
        text = data.decode(locale.getpreferredencoding(False), errors="replace")
    return text.replace("\r\n", "\n").replace("\r", "\n")


def descendants(listing: str, root: int) -> list[int]:
    """Process ids below `root`, given `ps -A -o pid=,ppid=` output."""
    children: dict[int, list[int]] = {}
    for line in listing.splitlines():
        fields = line.split()
        if len(fields) == 2 and all(x.isdigit() for x in fields):
            children.setdefault(int(fields[1]), []).append(int(fields[0]))
    found, queue = [], [root]
    while queue:
        below = children.get(queue.pop(), [])
        found += below
        queue += below
    return found


def kill_tree(proc: subprocess.Popen) -> None:
    """Kill a trial and the processes it started (a wrapper such as `uv run` leaves a child behind)."""
    try:
        if os.name == "nt":
            subprocess.run(["taskkill", "/T", "/F", "/PID", str(proc.pid)], capture_output=True)
        else:
            listing = subprocess.run(["ps", "-A", "-o", "pid=,ppid="], capture_output=True, text=True).stdout
            for pid in descendants(listing, proc.pid):
                try:
                    os.kill(pid, signal.SIGKILL)
                except OSError:  # already gone
                    pass
    except OSError:  # no taskkill or ps here: the trial itself is still killed below
        pass
    proc.kill()


def run_command(argv: list[str], cwd: Path, env: dict, timeout) -> tuple[str, str, int | None]:
    """Return (stdout, stderr, returncode); the return code is None after a timeout."""
    proc = subprocess.Popen(argv, cwd=cwd, env=env, stdout=subprocess.PIPE, stderr=subprocess.PIPE)
    code = None
    try:
        out, err = proc.communicate(timeout=timeout)
        code = proc.returncode
    except subprocess.TimeoutExpired:
        kill_tree(proc)
        try:
            out, err = proc.communicate(timeout=10)
        except subprocess.TimeoutExpired as exc:  # something still holds the pipes open
            out, err = exc.stdout, exc.stderr
    except BaseException:
        proc.kill()
        proc.wait()
        raise
    return decode_output(out), decode_output(err), code


def run_trial(plan: dict, trial: dict, runs: Path, cwd: Path) -> dict:
    tid = trial["trial_id"]
    argv = expand_command(plan, trial)
    artifacts = runs / f"{tid}.artifacts"
    artifacts.mkdir(parents=True, exist_ok=True)
    env = dict(os.environ)
    env.update({
        "AW_TRIAL_ID": tid,
        "AW_SEED": str(trial["seed"]),
        "AW_PARAMS_JSON": json.dumps(trial.get("params", {}), sort_keys=True),
        "AW_RUNS_DIR": str(runs.resolve()),
        "AW_ARTIFACT_DIR": str(artifacts.resolve()),
    })
    started, t0 = now_utc(), time.monotonic()
    stdout, stderr, returncode, error = "", "", None, None
    try:
        stdout, stderr, returncode = run_command(argv, cwd, env, plan.get("timeout_s"))
        if returncode is None:
            error = f"timeout after {plan.get('timeout_s')} s"
    except FileNotFoundError:
        error = f"command not found: {argv[0]}"
    except OSError as exc:
        error = f"cannot start {argv[0]}: {exc.strerror}"
    duration = time.monotonic() - t0
    metrics = {}
    if error is None:
        if returncode != 0:
            error = f"exit code {returncode}"
        else:
            metrics, error = parse_metrics(stdout, plan.get("expected_metrics", []))
    log_name = f"{tid}.log"
    (runs / log_name).write_text(
        f"$ {' '.join(argv)}\n--- stdout ---\n{stdout}\n--- stderr ---\n{stderr}\n", encoding="utf-8")
    record = {
        "record_version": RECORD_VERSION,
        "experiment": plan.get("name"),
        "trial_id": tid,
        "seed": trial["seed"],
        "params": trial.get("params", {}),
        "command": argv,
        "fingerprint": fingerprint(plan, trial),
        "status": "ok" if error is None else "failed",
        "error": error,
        "metrics": metrics,
        "returncode": returncode,
        "started_at": started,
        "finished_at": now_utc(),
        "duration_s": round(duration, 6),
        "revision": git_revision(cwd),
        "log": log_name,
    }
    atomic_write_json(record_path(runs, tid), record)
    return record


# ---------------------------------------------------------------- helpers

def default_runs(plan_path: Path) -> Path:
    return plan_path.resolve().parent / "runs"


def resolve_runs(args) -> Path:
    return Path(args.runs) if args.runs else default_runs(Path(args.plan))


def group_states(states: dict) -> dict:
    out = {s: [] for s in STATES}
    for tid, state in states.items():
        out[state].append(tid)
    return out


def print_problems(grouped: dict, orphans: list, out=sys.stderr) -> None:
    for state, hint in (("stale", "plan changed since this record was written"),
                        ("corrupt", "record is unreadable or inconsistent")):
        for tid in grouped[state]:
            print(f"  {state}: {tid} ({hint})", file=out)
    for name in orphans:
        print(f"  orphan record not in plan: {name}", file=out)


# ---------------------------------------------------------------- subcommands

def cmd_run(args) -> int:
    plan_path = Path(args.plan)
    plan = load_plan(plan_path)
    runs = resolve_runs(args)
    cwd = Path(args.cwd) if args.cwd else Path.cwd()
    if not cwd.is_dir():
        print(f"no such working directory: {cwd}", file=sys.stderr)
        return 2
    runs.mkdir(parents=True, exist_ok=True)
    states, _, orphans = classify(plan, runs)
    grouped = group_states(states)
    if grouped["stale"] or grouped["corrupt"]:
        print("refusing to run: existing records do not match the plan.", file=sys.stderr)
        print_problems(grouped, [], sys.stderr)
        print("Restore the plan, or move those records aside after deciding what they mean.",
              file=sys.stderr)
        return 2
    wanted = set(grouped["pending"])
    if args.retry_failed:
        wanted |= set(grouped["failed"])
    if args.only:
        unknown = sorted(set(args.only) - states.keys())
        if unknown:
            print(f"unknown trial id(s): {unknown}", file=sys.stderr)
            return 2
        wanted &= set(args.only)
    selected = [t for t in plan["trials"] if t["trial_id"] in wanted]
    if args.max_trials is not None:
        selected = selected[: args.max_trials]
    skipped_ok = len(grouped["ok"])
    print(f"{len(selected)} to run; {skipped_ok} already ok (kept); "
          f"{len(grouped['failed'])} failed"
          f"{' (retrying)' if args.retry_failed else ' (not retried; use --retry-failed)'}",
          file=sys.stderr)
    if args.dry_run:
        for trial in selected:
            print(json.dumps({"trial_id": trial["trial_id"], "command": expand_command(plan, trial)}))
        return 0
    lock = runs / ".lock"
    try:
        fd = os.open(lock, os.O_CREAT | os.O_EXCL | os.O_WRONLY)
    except FileExistsError:
        print(f"another runner holds {lock}. If no runner is active, delete the lock file.",
              file=sys.stderr)
        return 2
    failures = 0
    try:
        os.write(fd, f"{os.getpid()}\n".encode())
        os.close(fd)
        if classify(plan, runs)[0] != states:
            print("another runner changed the records just now; run the command again.", file=sys.stderr)
            return 2
        if (runs / ".LOCK").exists():  # case-insensitive disk, the default on Windows and macOS
            by_file: dict[str, str] = {}
            for tid in states:
                other = by_file.setdefault(tid.lower(), tid)
                if other != tid:
                    print(f"refusing to run: {other} and {tid} would share one record file on this disk. "
                          "Rename one of them.", file=sys.stderr)
                    return 2
        for i, trial in enumerate(selected, 1):
            rec = run_trial(plan, trial, runs, cwd)
            note = "" if rec["status"] == "ok" else f": {rec['error']}"
            print(f"[{i}/{len(selected)}] {trial['trial_id']} {rec['status']}{note} "
                  f"({rec['duration_s']:.3g} s)", file=sys.stderr)
            failures += rec["status"] != "ok"
    finally:
        lock.unlink(missing_ok=True)
    return 1 if failures else 0



def display_path(path: Path) -> str:
    """Path relative to the current directory when possible, so saved files carry no machine paths."""
    try:
        return os.path.relpath(path)
    except ValueError:
        return str(path)


def cmd_status(args) -> int:
    plan = load_plan(Path(args.plan))
    runs = resolve_runs(args)
    states, _, orphans = classify(plan, runs)
    grouped = group_states(states)
    if args.json:
        print(json.dumps({"runs": display_path(runs), "counts": {s: len(v) for s, v in grouped.items()},
                          "trials": grouped, "orphans": orphans}, indent=2))
        return 0
    print(f"plan: {args.plan}  runs: {display_path(runs)}")
    print("  ".join(f"{s}={len(grouped[s])}" for s in STATES))
    for state in ("pending", "failed", "stale", "corrupt"):
        ids = grouped[state]
        if ids:
            shown = ids if args.all or len(ids) <= 10 else ids[:10] + [f"... ({len(ids) - 10} more; --all)"]
            print(f"{state}: {' '.join(shown)}")
    if orphans:
        print(f"orphans: {' '.join(orphans)}")
    return 0


def cmd_check(args) -> int:
    plan = load_plan(Path(args.plan))
    runs = resolve_runs(args)
    states, records, orphans = classify(plan, runs)
    grouped = group_states(states)
    problems = []
    for tid in grouped["stale"]:
        problems.append(f"stale record: {tid}")
    for tid in grouped["corrupt"]:
        problems.append(f"corrupt record: {tid}")
    for name in orphans:
        problems.append(f"orphan record: {name}")
    expected = set(plan.get("expected_metrics", []))
    for tid in grouped["ok"]:
        metrics = records[tid].get("metrics", {})
        bad = sorted(k for k, v in metrics.items() if not is_finite_number(v))
        if bad:
            problems.append(f"{tid}: non-finite metric(s) {bad}")
        if expected - metrics.keys():
            problems.append(f"{tid}: missing metric(s) {sorted(expected - metrics.keys())}")
        if not (runs / records[tid].get("log", "")).is_file():
            problems.append(f"{tid}: log file missing")
    if args.complete:
        for tid in grouped["pending"]:
            problems.append(f"pending: {tid}")
        for tid in grouped["failed"]:
            problems.append(f"failed: {tid} ({records[tid].get('error')})")
    print("  ".join(f"{s}={len(grouped[s])}" for s in STATES))
    for p in problems:
        print(f"PROBLEM {p}")
    print("check passed" if not problems else f"check failed: {len(problems)} problem(s)")
    return 0 if not problems else 1


def _rows(plan: dict, records: dict, states: dict):
    params = sorted({k for t in plan["trials"] for k in t.get("params", {})})
    metrics = sorted({k for r in records.values() for k in r.get("metrics", {})})
    rows = []
    for trial in plan["trials"]:
        tid = trial["trial_id"]
        rec = records.get(tid, {})
        row = {"trial_id": tid, "state": states[tid], "seed": trial["seed"]}
        for p in params:
            row[f"param.{p}"] = _fmt_value(trial.get("params", {}).get(p, ""))
        for m in metrics:
            row[f"metric.{m}"] = rec.get("metrics", {}).get(m, "") if states[tid] == "ok" else ""
        rev = rec.get("revision") or {}
        row.update({"duration_s": rec.get("duration_s", ""), "commit": rev.get("commit", ""),
                    "dirty_tracked_files": rev.get("dirty_tracked_files", ""),
                    "error": rec.get("error") or ""})
        rows.append(row)
    return rows, params, metrics


def _write_out(text: str, out: str | None) -> None:
    if out:
        Path(out).write_text(text, encoding="utf-8")
        print(f"wrote {out}", file=sys.stderr)
    else:
        sys.stdout.write(text)


def cmd_export(args) -> int:
    plan = load_plan(Path(args.plan))
    states, records, _ = classify(plan, resolve_runs(args))
    rows, _, _ = _rows(plan, records, states)
    buf = io.StringIO()
    writer = csv.DictWriter(buf, fieldnames=list(rows[0].keys()), lineterminator="\n")
    writer.writeheader()
    writer.writerows(rows)
    _write_out(buf.getvalue(), args.out)
    return 0


def _g(x) -> str:
    return "" if x is None else f"{x:.6g}"


def cmd_summary(args) -> int:
    plan = load_plan(Path(args.plan))
    runs = resolve_runs(args)
    states, records, _ = classify(plan, runs)
    rows, params, metrics = _rows(plan, records, states)
    if args.group_by:
        group_by = args.group_by
    else:  # parameters that vary across trials
        group_by = [p for p in params if len({r[f"param.{p}"] for r in rows}) > 1]
    unknown = sorted(set(group_by) - set(params))
    if unknown:
        print(f"unknown parameter(s) for --group-by: {unknown}", file=sys.stderr)
        return 2
    chosen = args.metric or metrics
    unknown = sorted(set(chosen) - set(metrics))
    if unknown:
        print(f"metric(s) not present in any ok record: {unknown}", file=sys.stderr)
        return 2
    groups: dict[tuple, list] = {}
    for row in rows:
        groups.setdefault(tuple(row[f"param.{p}"] for p in group_by), []).append(row)
    stats = ["metric", "n_ok", "n_failed", "n_pending", "mean", "sd", "sem", "min", "median", "max"]
    labels = [f"param.{p}" if p in stats else p for p in group_by]  # a parameter may be called "mean"
    table = []
    for key, members in groups.items():
        counts = {s: sum(r["state"] == s for r in members) for s in STATES}
        for m in chosen:
            vals = [float(r[f"metric.{m}"]) for r in members
                    if r["state"] == "ok" and r[f"metric.{m}"] != ""]
            n = len(vals)
            sd = statistics.stdev(vals) if n > 1 else None
            table.append({
                **{p: v for p, v in zip(labels, key)},
                "metric": m, "n_ok": n, "n_failed": counts["failed"],
                "n_pending": counts["pending"] + counts["stale"] + counts["corrupt"],
                "mean": statistics.fmean(vals) if n else None, "sd": sd,
                "sem": sd / math.sqrt(n) if sd is not None else None,
                "min": min(vals) if n else None, "median": statistics.median(vals) if n else None,
                "max": max(vals) if n else None,
            })
    cols = labels + stats
    if args.format == "json":
        text = json.dumps(table, indent=2) + "\n"
    elif args.format == "csv":
        buf = io.StringIO()
        writer = csv.DictWriter(buf, fieldnames=cols, lineterminator="\n")
        writer.writeheader()
        for row in table:
            writer.writerow({k: (_g(v) if isinstance(v, float) else ("" if v is None else v))
                             for k, v in row.items()})
        text = buf.getvalue()
    else:
        totals = group_states(states)
        lines = [f"# Summary: {plan.get('name', Path(args.plan).stem)}", "",
                 f"- Plan: `{args.plan}`",
                 f"- Records: `{display_path(runs)}`",
                 "- Trials: " + ", ".join(f"{s} {len(totals[s])}" for s in STATES),
                 "- sd is the sample standard deviation; sem = sd / sqrt(n_ok). "
                 "Failed and pending trials are excluded from the statistics. "
                 "n_ok counts the ok trials that report the metric.", "",
                 "| " + " | ".join(cols) + " |", "|" + " --- |" * len(cols)]
        for row in table:
            cells = [_g(row[c]) if isinstance(row[c], float) or row[c] is None else str(row[c])
                     for c in cols]
            lines.append("| " + " | ".join(cells) + " |")
        text = "\n".join(lines) + "\n"
    _write_out(text, args.out)
    return 0


def _parse_value(text: str):
    try:
        return json.loads(text)
    except json.JSONDecodeError:
        return text


def _parse_seeds(text: str) -> list[int]:
    if ":" in text:
        lo, hi = text.split(":", 1)
        return list(range(int(lo), int(hi)))
    return [int(s) for s in text.split(",") if s.strip()]


def _slug(value) -> str:
    return re.sub(r"[^A-Za-z0-9.]+", "-", _fmt_value(value)).strip("-") or "x"


def _axis_slugs(values: list) -> list[str]:
    """One slug per value. Values whose slugs collide, such as -1 and 1, get a numbered suffix."""
    texts = [_fmt_value(v) for v in values]
    slugs = [_slug(v) for v in values]
    out = []
    for text, slug in zip(texts, slugs):
        same = list(dict.fromkeys(t for t, s in zip(texts, slugs) if s.lower() == slug.lower()))
        out.append(slug if len(same) == 1 else f"{slug}-v{same.index(text) + 1}")
    return out


def cmd_grid(args) -> int:
    try:
        command = json.loads(args.command)
    except json.JSONDecodeError:
        print('--command must be a JSON array, e.g. \'["python3", "sim.py", "--seed", "{seed}"]\'',
              file=sys.stderr)
        return 2
    axes = []
    for spec in args.param or []:
        name, sep, values = spec.partition("=")
        if not sep or not name or not values:
            print(f"bad --param {spec!r}; use name=v1,v2", file=sys.stderr)
            return 2
        axes.append((name, [_parse_value(v) for v in values.split(",")]))
    try:
        seeds = _parse_seeds(args.seeds)
    except ValueError:
        print(f"bad --seeds {args.seeds!r}; use start:stop or a comma list of integers", file=sys.stderr)
        return 2
    combos = [({}, [])]
    for name, values in axes:
        slugs = [f"{_slug(name)}-{s}" for s in _axis_slugs(values)]
        combos = [({**c, name: v}, parts + [s]) for c, parts in combos for v, s in zip(values, slugs)]
    trials = []
    for params, param_parts in combos:
        for seed in seeds:
            parts = param_parts + [f"s{seed}"]
            trials.append({"trial_id": "_".join(parts), "seed": seed, "params": params})
    plan = {"name": args.name, "command": command, "expected_metrics": [m.strip() for e in (args.expect or []) for m in e.split(",") if m.strip()],
            "trials": trials}
    if args.timeout:
        plan["timeout_s"] = args.timeout
    validate_plan(plan)  # before --force replaces a good plan
    text = json.dumps(plan, indent=2) + "\n"
    if args.out and Path(args.out).exists() and not args.force:
        print(f"{args.out} exists; pass --force to replace it", file=sys.stderr)
        return 2
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text, encoding="utf-8")
        print(f"wrote {args.out} ({len(trials)} trials)", file=sys.stderr)
    else:
        sys.stdout.write(text)
    return 0


LOCKFILES = ["uv.lock", "pyproject.toml", "requirements.txt", "requirements-lock.txt", "poetry.lock",
             "Pipfile.lock", "pixi.lock", "environment.yml", "conda-lock.yml"]
THREAD_VARS = ["OMP_NUM_THREADS", "MKL_NUM_THREADS", "OPENBLAS_NUM_THREADS",
               "VECLIB_MAXIMUM_THREADS", "NUMEXPR_NUM_THREADS", "PYTHONHASHSEED"]


def _tool_version(name: str):
    import shutil
    if not shutil.which(name):
        return None
    try:
        out = subprocess.run([name, "--version"], capture_output=True, text=True, timeout=10)
        return (out.stdout or out.stderr).strip().splitlines()[0] if (out.stdout or out.stderr) else ""
    except (OSError, subprocess.SubprocessError):
        return None


def environment_snapshot(cwd: Path, packages: list[str], tools: list[str]) -> dict:
    import importlib.metadata as md
    import platform
    versions = {}
    for name in packages:
        try:
            versions[name] = md.version(name)
        except md.PackageNotFoundError:
            versions[name] = None
    lockfiles = {}
    for name in LOCKFILES:
        path = cwd / name
        if path.is_file():
            lockfiles[name] = "sha256:" + hashlib.sha256(path.read_bytes()).hexdigest()
    return {
        "created_at": now_utc(),
        "python": {"version": platform.python_version(),
                   "implementation": platform.python_implementation(),
                   "virtualenv": sys.prefix != sys.base_prefix},
        "platform": {"system": platform.system(), "release": platform.release(),
                     "machine": platform.machine(), "cpu_count": os.cpu_count()},
        "packages": versions,
        "tools": {name: _tool_version(name) for name in tools},
        "thread_env": {name: os.environ.get(name) for name in THREAD_VARS},
        "lockfiles": lockfiles,
        "revision": git_revision(cwd),
    }


def cmd_env(args) -> int:
    packages = [x.strip() for item in (args.package or []) for x in item.split(",") if x.strip()]
    tools = [x.strip() for item in (args.tool or []) for x in item.split(",") if x.strip()]
    snap = environment_snapshot(Path(args.cwd or "."), packages, tools)
    text = json.dumps(snap, indent=2, sort_keys=True) + "\n"
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(text)
        print(f"wrote {args.out}", file=sys.stderr)
    else:
        sys.stdout.write(text)
    missing = [k for k, v in snap["packages"].items() if v is None]
    if missing:
        print(f"not installed for this interpreter: {', '.join(missing)}", file=sys.stderr)
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)

    def with_plan(p):
        p.add_argument("plan", help="path to plan.json")
        p.add_argument("--runs", help="per-run record directory (default: runs/ beside the plan)")
        return p

    p = sub.add_parser("grid", help="write a plan from a parameter grid and seeds")
    p.add_argument("--name", required=True)
    p.add_argument("--command", required=True, help="JSON array argv with {placeholders}")
    p.add_argument("--param", action="append", help="name=v1,v2 (values parsed as JSON when possible)")
    p.add_argument("--seeds", required=True, help="start:stop (half-open) or a comma list")
    p.add_argument("--expect", action="append", help="metric(s) every ok run must report; comma-separated or repeated")
    p.add_argument("--timeout", type=float, help="per-trial timeout in seconds")
    p.add_argument("--out", help="write the plan here instead of stdout")
    p.add_argument("--force", action="store_true", help="replace an existing --out file")
    p.set_defaults(func=cmd_grid)

    p = with_plan(sub.add_parser("run", help="run pending trials; rerunning resumes"))
    p.add_argument("--cwd", help="working directory for trial commands (default: current)")
    p.add_argument("--max-trials", type=int, help="run at most this many trials")
    p.add_argument("--only", nargs="+", metavar="TRIAL_ID", help="restrict to these trials")
    p.add_argument("--retry-failed", action="store_true", help="also rerun failed trials")
    p.add_argument("--dry-run", action="store_true", help="print the commands that would run")
    p.set_defaults(func=cmd_run)

    p = with_plan(sub.add_parser("status", help="count ok/failed/pending/stale/corrupt trials"))
    p.add_argument("--json", action="store_true")
    p.add_argument("--all", action="store_true", help="list every trial id, not the first 10 per state")
    p.set_defaults(func=cmd_status)

    p = with_plan(sub.add_parser("check", help="validate records against the plan"))
    p.add_argument("--complete", action="store_true", help="also require every trial to be ok")
    p.set_defaults(func=cmd_check)

    p = with_plan(sub.add_parser("export", help="write one CSV row per planned trial"))
    p.add_argument("--out")
    p.set_defaults(func=cmd_export)

    p = sub.add_parser("env", help="snapshot the interpreter, packages, tools, and revision as JSON")
    p.add_argument("--package", action="append",
                   help="distribution name(s) to record, comma-separated or repeated (e.g. numpy,scipy)")
    p.add_argument("--tool", action="append", help="command(s) whose --version to record (e.g. uv,typst)")
    p.add_argument("--cwd", help="project root for the revision and lockfiles (default: .)")
    p.add_argument("--out", help="write JSON here instead of stdout")
    p.set_defaults(func=cmd_env)

    p = with_plan(sub.add_parser("summary", help="per-group statistics of ok trials"))
    p.add_argument("--metric", action="append", help="metric to summarize (default: all)")
    p.add_argument("--group-by", action="append", help="parameter to group by (default: those that vary)")
    p.add_argument("--format", choices=("md", "csv", "json"), default="md")
    p.add_argument("--out")
    p.set_defaults(func=cmd_summary)
    return parser


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):  # a Windows pipe defaults to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except PlanError as exc:
        print(f"plan error: {exc}", file=sys.stderr)
        return 2
    except BrokenPipeError:
        # Output piped into something like `head` that stopped reading.
        os.dup2(os.open(os.devnull, os.O_WRONLY), sys.stdout.fileno())
        return 0


if __name__ == "__main__":
    sys.exit(main())
