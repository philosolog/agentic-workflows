#!/usr/bin/env python3
"""Read-only report of a Git working tree for a repository checkpoint.

Lists staged, unstaged, untracked, and conflicted paths, flags files that look
like credentials, local artifacts, or large binaries, and proposes the set of
files that are ready to commit after review. It never stages, commits, or
pushes. Standard library only.

    python3 <agentic-workflows>/scripts/checkpoint.py [--repo PATH] [--json]
"""

from __future__ import annotations

import argparse
import fnmatch
import json
import re
import subprocess
import sys
from pathlib import Path

KIND = {"M": "modified", "A": "added", "D": "deleted", "R": "renamed", "C": "copied",
        "T": "type changed"}

SECRET_NAMES = [".env", ".env.*", "*.env", "*.pem", "*.key", "*.p12", "*.pfx", "*.kdbx", "*.jks",
                "*.keystore", "*.ppk", ".git-credentials", "id_rsa*",
                "id_ed25519*", "id_ecdsa*", ".netrc", ".pypirc", "credentials*", "*credentials.json",
                "secrets.*", "*.secret", "*.secrets", "token*.txt"]
ARTIFACT_NAMES = ["__pycache__", "*.pyc", ".DS_Store", "Thumbs.db", ".ipynb_checkpoints",
                  "node_modules", ".venv", "venv", "*.swp", ".pytest_cache", ".mypy_cache"]
SECRET_PATTERNS = [
    ("private key block", re.compile(r"-----BEGIN [A-Z ]*PRIVATE KEY(?: BLOCK)?-----")),
    ("AWS access key id", re.compile(r"\b(?:AKIA|ASIA)[0-9A-Z]{16}\b")),
    ("GitHub token", re.compile(r"\b(gh[pousr]_[A-Za-z0-9]{30,}|github_pat_[A-Za-z0-9_]{20,})")),
    ("Slack token", re.compile(r"\bxox[baprs]-[A-Za-z0-9-]{10,}")),
    ("API key (sk-...)", re.compile(r"\bsk-[A-Za-z0-9_-]{20,}")),
    ("GitLab token", re.compile(r"\bglpat-[A-Za-z0-9_-]{20,}")),
    ("Google API key", re.compile(r"\bAIza[A-Za-z0-9_-]{35}")),
    ("Hugging Face token", re.compile(r"\bhf_[A-Za-z0-9]{30,}")),
    ("Stripe key", re.compile(r"\b[sr]k_live_[A-Za-z0-9]{16,}")),
    ("password in a URL", re.compile(r"://[^/\s:@'\"]{1,200}:[^/\s@'\"]{3,200}@")),
    # Names such as DB_PASSWORD, clientSecret, AWS_SECRET_ACCESS_KEY and the JSON key "password".
    ("assigned secret", re.compile(
        r"(?i)(?:api[_-]?key|secret(?:[_-]?access)?(?:[_-]?key)?|passw(?:or)?d|passphrase|token)"
        r"['\"]?\s*[:=]\s*['\"][^'\"\s]{8,}['\"]")),
    ("assigned secret", re.compile(
        r"(?m)^[ \t]*(?:export[ \t]+)?[A-Z0-9_]*(?:API_?KEY|SECRET(?:_ACCESS)?(?:_KEY)?|PASSWORD|TOKEN)"
        r"=[^\s'\"$<({]{8,}")),
]
SCAN_LIMIT = 1_000_000  # bytes scanned per file, or --max-mb if that is larger


class NotARepo(Exception):
    pass


def git_bytes(repo: Path, *args: str) -> bytes:
    # Without --no-optional-locks, `git status` rewrites .git/index to refresh its cache.
    proc = subprocess.run(["git", "--no-optional-locks", "-C", str(repo), *args], capture_output=True)
    if proc.returncode != 0:
        raise subprocess.CalledProcessError(proc.returncode, args, proc.stdout, proc.stderr)
    return proc.stdout


def git(repo: Path, *args: str) -> str:
    return git_bytes(repo, *args).decode("utf-8", errors="surrogateescape")  # Git writes paths as UTF-8


def redact_url(url: str) -> str:
    return re.sub(r"(?<=//)[^/\s]+@", "<redacted>@", url)


def parse_status(raw: str) -> dict:
    """Parse `git status --porcelain=v2 --branch -z --untracked-files=all`."""
    info = {"branch": None, "oid": None, "upstream": None, "ahead": None, "behind": None,
            "staged": [], "unstaged": [], "untracked": [], "conflicted": []}
    entries = raw.split("\0")
    i = 0
    while i < len(entries):
        entry = entries[i]
        i += 1
        if not entry:
            continue
        if entry.startswith("# branch.head "):
            info["branch"] = entry.split(" ", 2)[2]
        elif entry.startswith("# branch.oid "):
            info["oid"] = entry.split(" ", 2)[2]
        elif entry.startswith("# branch.upstream "):
            info["upstream"] = entry.split(" ", 2)[2]
        elif entry.startswith("# branch.ab "):
            _, _, a, b = entry.split(" ")
            info["ahead"], info["behind"] = int(a), -int(b)
        elif entry.startswith("1 "):
            parts = entry.split(" ", 8)
            _add_change(info, parts[1], parts[8], None)
        elif entry.startswith("2 "):
            parts = entry.split(" ", 9)
            orig = entries[i]
            i += 1
            _add_change(info, parts[1], parts[9], orig)
        elif entry.startswith("u "):
            info["conflicted"].append({"path": entry.split(" ", 10)[10]})
        elif entry.startswith("? "):
            info["untracked"].append({"path": entry[2:]})
    return info


def _add_change(info: dict, xy: str, path: str, orig: str | None) -> None:
    x, y = xy[0], xy[1]
    if x != ".":
        item = {"path": path, "kind": KIND.get(x, x)}
        if orig:
            item["from"] = orig
        info["staged"].append(item)
    if y != ".":
        info["unstaged"].append({"path": path, "kind": KIND.get(y, y)})


def _matches(path: str, patterns: list[str]) -> str | None:
    parts = Path(path).parts
    for pat in patterns:
        if any(fnmatch.fnmatchcase(part.lower(), pat.lower()) for part in parts):
            return pat
    return None


def scan_secrets(blob: bytes, where: str = "") -> list[str]:
    if blob[:2] in (b"\xff\xfe", b"\xfe\xff"):  # Windows PowerShell's `>` writes UTF-16
        text = blob.decode("utf-16", errors="replace")
    elif b"\0" in blob[:8192]:
        return []
    else:
        text = blob.decode("utf-8", errors="replace")
    flags = []
    for name, rx in SECRET_PATTERNS:
        m = rx.search(text)
        if m:
            line = text.count("\n", 0, m.start()) + 1
            flags.append(f"possible {name} at line {line}{where} (value not shown)")
    return flags


def flag_path(root: Path, path: str, max_bytes: int, staged_differs: bool = False) -> list[str]:
    flags = []
    pat = _matches(path, SECRET_NAMES)
    if pat:
        flags.append(f"file name looks like a credential ({pat})")
    pat = _matches(path, ARTIFACT_NAMES)
    if pat:
        flags.append(f"local artifact ({pat})")
    full = root / path
    if full.is_file():
        size = full.stat().st_size
        if size > max_bytes:
            flags.append(f"large file ({size / 1e6:.1f} MB)")
        with open(full, "rb") as fh:
            flags += scan_secrets(fh.read(max(SCAN_LIMIT, max_bytes)))
    if staged_differs:  # a commit takes the staged version, not the file on disk
        try:
            flags += scan_secrets(git_bytes(root, "cat-file", "blob", f":{path}"), " of the staged version")
        except subprocess.CalledProcessError:  # staged as a submodule or a deletion: no blob
            pass
    return flags


def build_report(repo: Path, max_bytes: int) -> dict:
    try:
        root = Path(git(repo, "rev-parse", "--show-toplevel").strip())
    except (subprocess.CalledProcessError, FileNotFoundError):
        raise NotARepo(str(repo)) from None
    info = parse_status(git(root, "status", "--porcelain=v2", "--branch", "-z",
                            "--untracked-files=all"))
    remotes = sorted({redact_url(line.split()[0] + " " + line.split()[1])
                      for line in git(root, "remote", "-v").splitlines() if line.strip()})
    try:
        head = git(root, "log", "-1", "--format=%h %s").strip()
    except subprocess.CalledProcessError:
        head = "(no commits yet)"
    changed = {}
    for group in ("staged", "unstaged", "untracked"):
        for item in info[group]:
            changed.setdefault(item["path"], set()).add(item.get("kind", "untracked"))
            if item.get("from"):  # the old path of a rename is part of the same change
                changed.setdefault(item["from"], set()).add("renamed away")
    flagged, ready = {}, []
    both = {it["path"] for it in info["staged"]} & {it["path"] for it in info["unstaged"]}
    for path in sorted(changed):
        flags = flag_path(root, path, max_bytes, path in both)
        if flags:
            flagged[path] = flags
        else:
            ready.append(path)
    for item in info["conflicted"]:
        flagged.setdefault(item["path"], []).append("unresolved merge conflict")
        if item["path"] in ready:
            ready.remove(item["path"])
    return {"root": str(root), "branch": info["branch"], "head": head,
            "upstream": info["upstream"], "ahead": info["ahead"], "behind": info["behind"],
            "remotes": remotes, "staged": info["staged"], "unstaged": info["unstaged"],
            "untracked": info["untracked"], "conflicted": info["conflicted"],
            "flagged": flagged, "ready_after_review": ready, "clean": not changed and not info["conflicted"]}


def _section(title: str, items: list, fmt, fold: int = 0) -> list[str]:
    lines = [f"## {title} ({len(items)})", ""]
    lines += [f"- {text}" for text in _fold([fmt(it) for it in items], fold)] or ["- none"]
    return lines + [""]


def _fold(lines: list[str], limit: int) -> list[str]:
    """Collapse more than `limit` entries from one directory (same note) into one line."""
    if limit <= 0:
        return lines
    groups: dict[tuple[str, str], list[str]] = {}
    for line in lines:
        m = re.match(r"`([^`]*)`(.*)$", line)
        if not m or "/" not in m.group(1):
            groups.setdefault((line, ""), []).append(line)
            continue
        groups.setdefault((m.group(1).rsplit("/", 1)[0] + "/", m.group(2)), []).append(line)
    out = []
    for (key, note), members in groups.items():
        if len(members) > limit:
            out.append(f"`{key}` ({len(members)} files){note}")
        else:
            out.extend(members)
    return out


def render_markdown(r: dict, fold: int = 8) -> str:
    up = r["upstream"] or "no upstream"
    ab = "" if r["ahead"] is None else f", ahead {r['ahead']}, behind {r['behind']}"
    lines = ["# Repository checkpoint report", "",
             f"- Repository: `{r['root']}`",
             f"- Branch: `{r['branch']}` ({up}{ab})",
             f"- HEAD: {r['head']}",
             "- Remotes: " + (", ".join(f"`{x}`" for x in r["remotes"]) or "none"),
             f"- Working tree: {'clean' if r['clean'] else 'has changes'}", ""]

    def change(it):
        src = f" (from `{it['from']}`)" if it.get("from") else ""
        return f"`{it['path']}`: {it['kind']}{src}"

    lines += _section("Staged", r["staged"], change)
    lines += _section("Modified, not staged", r["unstaged"], change)
    lines += _section("Untracked", r["untracked"], lambda it: f"`{it['path']}`", fold)
    if r["conflicted"]:
        lines += _section("Conflicted", r["conflicted"], lambda it: f"`{it['path']}`")
    lines += _section("Needs a decision", sorted(r["flagged"].items()),
                      lambda kv: f"`{kv[0]}`: {'; '.join(kv[1])}", fold)
    lines += _section("Ready to commit after review", r["ready_after_review"], lambda p: f"`{p}`", fold)
    if fold and any(re.search(r"` \(\d+ files\)", line) for line in lines):
        lines.append(f"Directories with more than {fold} entries are folded into one line; "
                     "use `--full` or `--json` for every path.")
        lines.append("")
    lines.append("This report is read-only: nothing was staged, committed, or pushed.")
    return "\n".join(lines) + "\n"


def main(argv=None) -> int:
    for stream in (sys.stdout, sys.stderr):  # a Windows pipe defaults to a legacy code page
        if hasattr(stream, "reconfigure"):
            stream.reconfigure(encoding="utf-8", errors="backslashreplace")
    parser = argparse.ArgumentParser(description=__doc__,
                                     formatter_class=argparse.RawDescriptionHelpFormatter)
    parser.add_argument("--repo", default=".", help="path inside the repository (default: .)")
    parser.add_argument("--json", action="store_true", help="print JSON instead of Markdown")
    parser.add_argument("--max-mb", type=float, default=5.0, help="flag files larger than this")
    parser.add_argument("--full", action="store_true", help="list every path instead of folding large directories")
    args = parser.parse_args(argv)
    try:
        report = build_report(Path(args.repo), int(args.max_mb * 1e6))
    except NotARepo as exc:
        print(f"not a git repository: {exc}", file=sys.stderr)
        return 2
    print(json.dumps(report, indent=2) if args.json else render_markdown(report, 0 if args.full else 8), end="")
    return 0


if __name__ == "__main__":
    sys.exit(main())
