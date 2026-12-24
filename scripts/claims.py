#!/usr/bin/env python3
"""Check a claim ledger against its evidence and the documents that cite it.

A claim ledger is a CSV file with one row per claim a write-up wants to make.
Columns: id, claim, scope, evidence, check, status, notes. `evidence` is a
semicolon-separated list of paths relative to the project root, each optionally
followed by `#anchor` (a line, row, or heading that the reader should look at).
`status` is one of proposed, supported, rejected, unresolved.

Documents cite claims with a comment on or near the sentence that makes them:

    Antithetic sampling cut the error about 5.7 times. // claim: C1      (Typst)
    ... about 5.7 times. % claim: C1, C2                                 (LaTeX)

Standard library only. Run it from the project root, for example:

    python3 <agentic-workflows>/scripts/claims.py check writeup/claims.csv --doc writeup/main.typ

Exit status: 0 when the check passes, 1 when it finds problems, 2 on a usage
error (missing ledger, bad columns).
"""

from __future__ import annotations

import argparse
import csv
import json
import re
import sys
from pathlib import Path

COLUMNS = ["id", "claim", "scope", "evidence", "check", "status", "notes"]
STATUSES = ("proposed", "supported", "rejected", "unresolved")
ID_RE = re.compile(r"^[A-Za-z][A-Za-z0-9._-]*$")
CITE_RE = re.compile(r"(?://|%)\s*claims?:\s*([A-Za-z0-9._,;\s-]+)")


class LedgerError(Exception):
    pass


def load_ledger(path: Path) -> list[dict]:
    if not path.is_file():
        raise LedgerError(f"no ledger at {path}")
    with path.open(newline="", encoding="utf-8-sig") as fh:
        reader = csv.DictReader(fh)
        missing = [c for c in COLUMNS[:6] if c not in (reader.fieldnames or [])]
        if missing:
            raise LedgerError(f"{path}: missing column(s) {missing}; expected {COLUMNS}")
        rows = []
        for line, row in enumerate(reader, start=2):
            row = {k: (v or "").strip() for k, v in row.items() if k is not None}
            if not any(row.values()):
                continue
            row["_line"] = line
            rows.append(row)
    return rows


def split_evidence(field: str) -> list[tuple[str, str]]:
    items = []
    for part in field.split(";"):
        part = part.strip()
        if part:
            path, _, anchor = part.partition("#")
            items.append((path.strip(), anchor.strip()))
    return items


def citations(doc: Path) -> dict[str, list[int]]:
    """Claim ids cited in a document, with the line numbers that cite them."""
    found: dict[str, list[int]] = {}
    for n, line in enumerate(doc.read_text(encoding="utf-8").splitlines(), start=1):
        for m in CITE_RE.finditer(line):
            for cid in re.split(r"[,;\s]+", m.group(1).strip()):
                if cid:
                    found.setdefault(cid, []).append(n)
    return found


def check(ledger: Path, root: Path, docs: list[Path], strict: bool) -> tuple[list[str], list[str]]:
    problems: list[str] = []
    warnings: list[str] = []
    rows = load_ledger(ledger)
    by_id: dict[str, dict] = {}
    for row in rows:
        where = f"{ledger.name}:{row['_line']}"
        cid = row["id"]
        if not ID_RE.match(cid):
            problems.append(f"{where}: bad claim id {cid!r}")
            continue
        if cid in by_id:
            problems.append(f"{where}: duplicate claim id {cid}")
            continue
        by_id[cid] = row
        if row["status"] not in STATUSES:
            problems.append(f"{where}: {cid} has status {row['status']!r}; use one of {', '.join(STATUSES)}")
        if not row["claim"]:
            problems.append(f"{where}: {cid} has no claim text")
        if row["status"] == "supported":
            evidence = split_evidence(row["evidence"])
            if not evidence:
                problems.append(f"{where}: {cid} is supported but lists no evidence")
            for rel, anchor in evidence:
                target = (root / rel).resolve()
                if target == root.resolve():
                    problems.append(f"{where}: {cid} evidence names no file: {rel or '#' + anchor}")
                elif root.resolve() not in target.parents:
                    problems.append(f"{where}: {cid} evidence is outside the project: {rel}")
                elif not target.exists():
                    problems.append(f"{where}: {cid} evidence not found: {rel}")
            if not row["check"]:
                problems.append(f"{where}: {cid} is supported but says nothing in 'check' "
                                "about how the evidence supports it")
            if not row["scope"]:
                warnings.append(f"{where}: {cid} is supported but has no scope "
                                "(the conditions under which it holds)")

    cited: dict[str, list[str]] = {}
    for doc in docs:
        if not doc.is_file():
            problems.append(f"document not found: {doc}")
            continue
        for cid, lines in citations(doc).items():
            for n in lines:
                cited.setdefault(cid, []).append(f"{doc.name}:{n}")
    for cid, places in sorted(cited.items()):
        row = by_id.get(cid)
        if row is None:
            problems.append(f"{places[0]}: cites {cid}, which is not in the ledger")
        elif row["status"] != "supported":
            problems.append(f"{places[0]}: cites {cid}, whose status is {row['status']}")
    if docs:
        for cid, row in by_id.items():
            if row["status"] == "supported" and cid not in cited:
                msg = f"{ledger.name}:{row['_line']}: supported claim {cid} is not cited in any document"
                (problems if strict else warnings).append(msg)
    return problems, warnings


def cmd_check(args) -> int:
    ledger = Path(args.ledger)
    problems, warnings = check(ledger, Path(args.root), [Path(d) for d in args.doc or []],
                               args.strict)
    for w in warnings:
        print(f"WARNING {w}")
    for p in problems:
        print(f"PROBLEM {p}")
    if problems:
        print(f"check failed: {len(problems)} problem(s), {len(warnings)} warning(s)")
        return 1
    print(f"check passed ({len(warnings)} warning(s))")
    return 0


def cmd_status(args) -> int:
    rows = load_ledger(Path(args.ledger))
    counts = {s: [r["id"] for r in rows if r["status"] == s] for s in STATUSES}
    other = [r["id"] for r in rows if r["status"] not in STATUSES]
    if args.json:
        print(json.dumps({"counts": {s: len(v) for s, v in counts.items()}, "claims": counts,
                          "invalid_status": other}, indent=2))
        return 0
    print("  ".join(f"{s}={len(v)}" for s, v in counts.items()))
    for s in ("proposed", "unresolved"):
        if counts[s]:
            print(f"{s}: {' '.join(counts[s])}")
    if other:
        print(f"invalid status: {' '.join(other)}")
    return 0


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    sub = parser.add_subparsers(dest="cmd", required=True)
    p = sub.add_parser("check", help="validate the ledger, its evidence, and document citations")
    p.add_argument("ledger", help="path to the claim ledger CSV")
    p.add_argument("--doc", action="append", help="document that cites claims (repeatable)")
    p.add_argument("--root", default=".", help="project root that evidence paths are relative to")
    p.add_argument("--strict", action="store_true", help="fail when a supported claim is never cited")
    p.set_defaults(func=cmd_check)
    p = sub.add_parser("status", help="count claims by status")
    p.add_argument("ledger")
    p.add_argument("--json", action="store_true")
    p.set_defaults(func=cmd_status)
    return parser


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):  # a Windows pipe defaults to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    args = build_parser().parse_args(argv)
    try:
        return args.func(args)
    except LedgerError as exc:
        print(f"ledger error: {exc}", file=sys.stderr)
        return 2
    except UnicodeDecodeError:
        print("ledger error: the ledger or a document is not UTF-8 text; save it as UTF-8", file=sys.stderr)
        return 2


if __name__ == "__main__":
    sys.exit(main())
