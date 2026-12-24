#!/usr/bin/env python3
"""Mechanical checks for the exam-grader workflow.

An exam directory (EXAM) holds one past-exam attempt:

    EXAM/meta.csv          problem,points,confidence,minutes  (filled while sitting the exam)
    EXAM/problems/<P>.md   the problem statement
    EXAM/key/<P>.md        official solution and marking scheme (sealed until grading)
    EXAM/answers/<P>.md    confirmed transcription of the attempt; contains "confirmed: yes"
    EXAM/grades.csv        problem,grader,score,verdict,location  (one row per grader;
                           grader "me" is the student's own ruling and is final)

The error log is a CSV shared by all exams:

    date,course,exam,problem,class,original_model,real_model,missed_signal,
    root_concept,prevention,card,next_revisit,status

Commands:

    status EXAM               what exists for each problem, stage by stage
    packet EXAM P [--out F]   blinded grader input for one problem (never reads meta.csv)
    tally EXAM                median of the graders, flags, final grade, review order
    calibration EXAM...       stated confidence against full-credit rate, and Brier score
    errors LOG [--due DATE]   validate the error log; list open rows due on or before DATE

Standard library only. Exit status: 0 when the check passes, 1 when it finds
problems, 2 on a usage error (missing file, bad column, bad number).
"""

from __future__ import annotations

import argparse
import csv
import math
import re
import statistics
import sys
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
PROMPT = ROOT / "templates" / "grader-prompt.md"
META_COLUMNS = ["problem", "points", "confidence", "minutes"]
GRADE_COLUMNS = ["problem", "grader", "score", "verdict", "location"]
ERROR_COLUMNS = ["date", "course", "exam", "problem", "class", "original_model", "real_model",
                 "missed_signal", "root_concept", "prevention", "card", "next_revisit", "status"]
VERDICTS = ("CORRECT", "PARTIAL", "WRONG", "UNCLEAR")
CLASSES = ("slip", "pattern", "concept", "knowledge", "process")
NEEDS_CARD = ("concept", "knowledge")
STATUSES = ("open", "retired")
CONFIRMED_RE = re.compile(r"^\s*confirmed:\s*yes\s*$", re.I | re.M)
# Words that tell a grader how the student feels about an answer.
LEAK_RE = re.compile(r"\b(confiden\w*|i think|not sure|unsure|probably (?:right|wrong)|"
                     r"i(?:['\u2019]m| am) sure|pretty sure|guess(?:ed|ing)?)\b", re.I)
# Statistics terms that contain "confidence" but say nothing about the student.
STATS_RE = re.compile(r"\bconfidence[ -](?:intervals?|regions?|bands?|bounds?|limits?|sets?|coefficients?)\b|"
                      r"\d\s*\\?%\s+confidence\s+levels?\b", re.I)
CONF_BINS = ((0, 20), (20, 40), (40, 60), (60, 80), (80, 101))


class InputError(Exception):
    pass


def read_csv(path: Path, columns: list[str]) -> list[dict]:
    if not path.is_file():
        raise InputError(f"no file at {path}")
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in columns if c not in (reader.fieldnames or [])]
        if missing:
            raise InputError(f"{path}: missing column(s) {missing}; expected {columns}")
        rows = []
        for line, row in enumerate(reader, start=2):
            row = {k: (v or "").strip() for k, v in row.items() if k is not None}
            if any(row.values()):
                row["_line"] = line
                rows.append(row)
    return rows


def number(value: str, where: str, field: str) -> float:
    try:
        result = float(value)
    except ValueError:
        result = math.nan
    if not math.isfinite(result):
        raise InputError(f"{where}: {field} {value!r} is not a number")
    return result


def load_meta(exam: Path, need_attempt: bool = True) -> list[dict]:
    rows = read_csv(exam / "meta.csv", META_COLUMNS)
    if not rows:
        raise InputError(f"{exam / 'meta.csv'}: no problems listed")
    seen = set()
    for row in rows:
        where = f"meta.csv:{row['_line']}"
        if not row["problem"] or row["problem"] in seen:
            raise InputError(f"{where}: missing or duplicate problem id {row['problem']!r}")
        seen.add(row["problem"])
        row["points"] = number(row["points"], where, "points")
        if row["confidence"]:
            row["confidence"] = number(row["confidence"], where, "confidence")
            if not 0 <= row["confidence"] <= 100:
                raise InputError(f"{where}: confidence must be 0 to 100")
        elif need_attempt:
            raise InputError(f"{where}: {row['problem']} has no confidence recorded")
        else:
            row["confidence"] = None
    return rows


def load_grades(exam: Path, meta: list[dict]) -> dict[str, list[dict]]:
    points = {m["problem"]: m["points"] for m in meta}
    by_problem: dict[str, list[dict]] = {p: [] for p in points}
    seen = set()
    for row in read_csv(exam / "grades.csv", GRADE_COLUMNS):
        where = f"grades.csv:{row['_line']}"
        if row["problem"] not in points:
            raise InputError(f"{where}: problem {row['problem']!r} is not in meta.csv")
        grader = row["grader"].lower()
        if grader != "me" and (row["problem"], grader) in seen:
            raise InputError(f"{where}: second row for grader {row['grader']!r} on {row['problem']}; "
                             "keep one row per grader")
        seen.add((row["problem"], grader))
        row["score"] = number(row["score"], where, "score")
        if not 0 <= row["score"] <= points[row["problem"]]:
            raise InputError(f"{where}: score {row['score']:g} is outside 0..{points[row['problem']]:g}")
        row["verdict"] = row["verdict"].upper()
        if row["verdict"] not in VERDICTS:
            raise InputError(f"{where}: verdict {row['verdict']!r}; use one of {', '.join(VERDICTS)}")
        by_problem[row["problem"]].append(row)
    return by_problem


def tally(exam: Path, spread_fraction: float) -> list[dict]:
    meta = load_meta(exam)
    grades = load_grades(exam, meta)
    results = []
    for m in meta:
        rows = grades[m["problem"]]
        mine = [r for r in rows if r["grader"].lower() == "me"]
        graders = [r for r in rows if r["grader"].lower() != "me"]
        flags = []
        median = None
        if not graders:
            flags.append("no grader scores")
        else:
            scores = [r["score"] for r in graders]
            median = statistics.median(scores)
            if len(graders) < 3:
                flags.append(f"only {len(graders)} grader(s)")
            spread = max(scores) - min(scores)
            if spread >= max(1.0, spread_fraction * m["points"]):
                flags.append(f"graders disagree by {spread:g}")
            if any(r["verdict"] == "UNCLEAR" for r in graders):
                flags.append("a grader marked it UNCLEAR")
            if median < m["points"] / 2:
                flags.append("below half credit")
        final = mine[-1]["score"] if mine else median
        results.append({**m, "graders": graders, "median": median, "flags": flags,
                        "ruled": bool(mine), "final": final})
    return results


def cmd_status(args) -> int:
    exam = Path(args.exam)
    meta = load_meta(exam, need_attempt=False)
    graded = {}
    if (exam / "grades.csv").is_file():
        graded = {p: len(rows) for p, rows in load_grades(exam, meta).items()}
    for m in meta:
        p = m["problem"]
        answer = exam / "answers" / f"{p}.md"
        confirmed = answer.is_file() and bool(CONFIRMED_RE.search(answer.read_text(encoding="utf-8-sig")))
        cells = {"statement": (exam / "problems" / f"{p}.md").is_file(),
                 "attempt": m["confidence"] is not None and bool(m["minutes"]),
                 "confirmed": confirmed,
                 "key": (exam / "key" / f"{p}.md").is_file()}
        print(f"{p:<8} " + " ".join(f"{k}={'yes' if v else 'no'}" for k, v in cells.items())
              + f" grades={graded.get(p, 0)}")
    return 0


def cmd_packet(args) -> int:
    exam, p = Path(args.exam), args.problem
    files = {name: exam / name / f"{p}.md" for name in ("problems", "key", "answers")}
    for path in files.values():
        if not path.is_file():
            raise InputError(f"no file at {path}")
    if not PROMPT.is_file():
        raise InputError(f"grader prompt missing at {PROMPT}")
    answer = files["answers"].read_text(encoding="utf-8-sig")
    problems = []
    if not CONFIRMED_RE.search(answer):
        problems.append(f"answers/{p}.md: transcription not confirmed (add a line 'confirmed: yes')")
    for n, line in enumerate(answer.splitlines(), start=1):
        if LEAK_RE.search(STATS_RE.sub("", line)):
            problems.append(f"answers/{p}.md:{n}: tells the grader how sure the student is: {line.strip()}")
    if problems:
        for msg in problems:
            print(f"PROBLEM {msg}")
        print("packet not written: fix the answer file first")
        return 1
    answer = CONFIRMED_RE.sub("", answer).strip()
    packet = (PROMPT.read_text(encoding="utf-8").strip()
              + f"\n\n## Problem {p}\n\n" + files["problems"].read_text(encoding="utf-8-sig").strip()
              + "\n\n## Official solution and marking scheme\n\n"
              + files["key"].read_text(encoding="utf-8-sig").strip()
              + "\n\n## Answer to grade\n\n" + answer + "\n")
    if args.out:
        Path(args.out).parent.mkdir(parents=True, exist_ok=True)
        Path(args.out).write_text(packet, encoding="utf-8")
        print(args.out)
    else:
        sys.stdout.write(packet)
    return 0


def review_order(results: list[dict], high: float, low: float) -> list[tuple[str, dict]]:
    order = []
    done = [r for r in results if r["final"] is not None]
    for label, test in (
        ("confident but wrong", lambda r: r["final"] < r["points"] and r["confidence"] >= high),
        ("right but unsure", lambda r: r["final"] >= r["points"] and r["confidence"] <= low),
        ("lost points", lambda r: r["final"] < r["points"] and r["confidence"] < high),
    ):
        order += [(label, r) for r in done if test(r)]
    return order


def cmd_tally(args) -> int:
    results = tally(Path(args.exam), args.spread)
    pending = []
    for r in results:
        scores = ",".join(f"{g['score']:g}" for g in r["graders"]) or "-"
        final = "-" if r["final"] is None else f"{r['final']:g}"
        note = "ok"
        if r["ruled"]:
            note = "your ruling"
        elif r["flags"]:
            note = "FLAG " + "; ".join(r["flags"]) + " -> needs your ruling"
            pending.append(r["problem"])
        print(f"{r['problem']:<8} {final}/{r['points']:g}  graders {scores}  {note}")
    total = sum(r["final"] or 0 for r in results)
    print(f"total    {total:g}/{sum(r['points'] for r in results):g}")
    print("review order:")
    for label, r in review_order(results, args.high, args.low):
        print(f"  {r['problem']:<8} {label} (confidence {r['confidence']:g})")
    if pending:
        print(f"tally incomplete: rule on {' '.join(pending)} with a 'me' row in grades.csv")
        return 1
    print("tally complete")
    return 0


def cmd_calibration(args) -> int:
    pairs, unsettled = [], 0
    for exam in args.exam:
        for r in tally(Path(exam), args.spread):
            if r["flags"] and not r["ruled"]:
                unsettled += 1  # the median is not a grade until the student rules on it
            else:
                pairs.append((r["confidence"], 1.0 if r["final"] >= r["points"] else 0.0))
    if unsettled:
        print(f"left out {unsettled} problem(s) that still need your ruling; see tally")
    if not pairs:
        raise InputError("no settled grades")
    print("confidence  problems  stated  full credit")
    for lo, hi in CONF_BINS:
        group = [(c, y) for c, y in pairs if lo <= c < hi]
        if group:
            stated = statistics.mean(c for c, _ in group)
            actual = 100 * statistics.mean(y for _, y in group)
            print(f"{lo:>3}-{min(hi, 100):<3}     {len(group):>8}  {stated:>5.0f}%  {actual:>10.0f}%")
    brier = statistics.mean((c / 100 - y) ** 2 for c, y in pairs)
    print(f"Brier score {brier:.3f} over {len(pairs)} problem(s) (0 is perfect; always saying 50% scores 0.250)")
    return 0


def parse_date(value: str, where: str, field: str, problems: list[str]):
    try:
        return date.fromisoformat(value)
    except ValueError:
        problems.append(f"{where}: {field} {value!r} is not a YYYY-MM-DD date")
        return None


def cmd_errors(args) -> int:
    path = Path(args.log)
    rows = read_csv(path, ERROR_COLUMNS)
    problems = []
    due = []
    try:
        today = date.fromisoformat(args.due) if args.due else None
    except ValueError:
        raise InputError(f"--due {args.due!r} is not a YYYY-MM-DD date") from None
    for row in rows:
        where = f"{path.name}:{row['_line']}"
        logged = parse_date(row["date"], where, "date", problems)
        if row["class"] not in CLASSES:
            problems.append(f"{where}: class {row['class']!r}; use one of {', '.join(CLASSES)}")
        if row["status"] not in STATUSES:
            problems.append(f"{where}: status {row['status']!r}; use one of {', '.join(STATUSES)}")
        if not row["root_concept"]:
            problems.append(f"{where}: no root_concept")
        revisit = None
        if row["next_revisit"]:
            revisit = parse_date(row["next_revisit"], where, "next_revisit", problems)
            if revisit and logged and revisit < logged:
                problems.append(f"{where}: next_revisit is before the date the error was logged")
        if row["status"] == "open" and row["class"] in NEEDS_CARD:
            if not row["card"]:
                problems.append(f"{where}: {row['class']} error has no changed-problem card")
            if not row["next_revisit"]:
                problems.append(f"{where}: {row['class']} error has no next_revisit date")
        if today and revisit and row["status"] == "open" and revisit <= today:
            due.append(row)
    for p in problems:
        print(f"PROBLEM {p}")
    if today:
        print(f"due on or before {today.isoformat()}: {len(due)}")
        for row in due:
            print(f"  {row['next_revisit']}  {row['course']} {row['exam']} {row['problem']}: {row['root_concept']}")
    if problems:
        print(f"check failed: {len(problems)} problem(s)")
        return 1
    print(f"check passed ({len(rows)} row(s))")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("status", help="show what exists for each problem")
    p.add_argument("exam")
    p.set_defaults(func=cmd_status)
    p = sub.add_parser("packet", help="write a blinded grader input for one problem")
    p.add_argument("exam")
    p.add_argument("problem")
    p.add_argument("--out", help="write the packet here instead of stdout")
    p.set_defaults(func=cmd_packet)
    for name, func, help_text in (("tally", cmd_tally, "combine grader scores and flag problems"),
                                  ("calibration", cmd_calibration, "confidence against results")):
        p = sub.add_parser(name, help=help_text)
        p.add_argument("exam", nargs="+" if name == "calibration" else None)
        p.add_argument("--spread", type=float, default=0.25,
                       help="flag when graders differ by this fraction of the points (default 0.25)")
        p.add_argument("--high", type=float, default=70, help="confidence counted as sure (default 70)")
        p.add_argument("--low", type=float, default=50, help="confidence counted as unsure (default 50)")
        p.set_defaults(func=func)
    p = sub.add_parser("errors", help="validate the error log and list due re-attempts")
    p.add_argument("log")
    p.add_argument("--due", help="list open rows whose next_revisit is on or before this date")
    p.set_defaults(func=cmd_errors)
    return parser


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):  # a Windows pipe defaults to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except InputError as exc:
        print(f"input error: {exc}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print("input error: a file is not UTF-8 text; save it as UTF-8", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
