"""Build the local Codex plugin and an upload archive for ChatGPT."""

import argparse
import hashlib
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = ROOT / ".openai-package"
POLICY = "policy:\n  products: [CHAT, CODEX]\n  allow_implicit_invocation: false\n"
HELPERS = ("checkpoint.py", "claims.py", "exams.py", "trials.py")


def package_files():
    claude = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    manifest = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": claude["name"],
        "version": "0.1.1",
        "description": "Private workflows for repository checkpoints, numerical experiments, research write-ups, posters, talks, manuscript planning, editing, Git messages, tmux, uv, and practice-exam grading.",
    }
    files = {"plugin.json": json.dumps(manifest, indent=2).encode() + b"\n"}
    resources = [
        *sorted((ROOT / "workflows").glob("*.md")),
        *sorted((ROOT / "references").glob("*.md")),
        *sorted((ROOT / "templates").glob("*.md")),
        *sorted((ROOT / "templates").glob("*.csv")),
        *(ROOT / "scripts" / helper for helper in HELPERS),
    ]
    resources = {p.relative_to(ROOT).as_posix(): p.read_bytes() for p in resources}
    helper_links = "\n".join(
        f"- [{helper}]({helper}.md) "
        f"(SHA-256: `{hashlib.sha256(resources[f'scripts/{helper}']).hexdigest()}`)"
        for helper in HELPERS
    )
    for workflow in sorted((ROOT / "workflows").glob("*.md")):
        name = workflow.stem
        skill = f"skills/{name}"
        source = ROOT / ".claude/skills" / name / "SKILL.md"
        description = next(
            line for line in source.read_text(encoding="utf-8").splitlines()
            if line.startswith("description: ")
        )
        files[f"{skill}/SKILL.md"] = f"""---
name: {name}
{description}
---

Use this workflow only when the user explicitly requests it.

Read [the workflow](playbook/workflows/{name}.md) and follow its stages and advance checks.
Resolve `<agentic-workflows>` to the `playbook/` directory beside this skill's
`SKILL.md`. Use its bundled references, templates, and Python helpers.

In Codex, use the current target project and read its instructions first. In
ChatGPT, use the target project files the user has made available in the
session. Use a separate writable copy when working with uploaded files.

[Python helper access in ChatGPT](python-helpers.md) covers copying a bundled
script into the execution sandbox when its original path is unavailable.

Run commands from the target project root. If project access, Git, a compiler,
or another required capability is missing, report the blocked step and which
checks remain pending. Return generated project files for download when
working in a session sandbox.

Keep outputs in the target project. A commit or push requires explicit
authorization for that action in the current conversation.
""".encode()
        files[f"{skill}/agents/openai.yaml"] = POLICY.encode()
        for path, content in resources.items():
            files[f"{skill}/playbook/{path}"] = content
        files[f"{skill}/python-helpers.md"] = f"""# Python helper access in ChatGPT

If ChatGPT cannot access a bundled `.py` file from its execution sandbox,
open the matching Markdown resource with the installed skill's file reader.
Read all lines, using additional line ranges if needed. Write the exact contents
inside the Python fence to a temporary `.py` file in the execution sandbox.
Preserve indentation and the final newline. Check its SHA-256 against the
value below before executing it. Run that temporary script with the workflow's
original arguments. If the hash differs, reread the source and correct the
copy before running it.

{helper_links}
""".encode()
        for helper in HELPERS:
            source_bytes = resources[f"scripts/{helper}"]
            files[f"{skill}/{helper}.md"] = (
                b"````python\n" + source_bytes + b"````\n"
            )
    return manifest["name"], files


def write_archive(path, files):
    path.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(path, "w") as bundle:
        for relative, content in sorted(files.items()):
            bundle.writestr(ZipInfo(relative), content, compress_type=ZIP_DEFLATED)


def main():
    parser = argparse.ArgumentParser(description=__doc__)
    parser.add_argument("--zip", type=Path, help="Output archive path")
    args = parser.parse_args()
    name, files = package_files()
    archive = args.zip or PACKAGE_DIR / f"{name}.zip"
    package = PACKAGE_DIR / name
    for relative, content in files.items():
        destination = package / relative
        destination.parent.mkdir(parents=True, exist_ok=True)
        destination.write_bytes(content)

    write_archive(archive, files)
    for workflow in sorted((ROOT / "workflows").glob("*.md")):
        skill = workflow.stem
        prefix = f"skills/{skill}/"
        skill_files = {
            path.removeprefix("skills/"): content
            for path, content in files.items()
            if path.startswith(prefix)
        }
        write_archive(PACKAGE_DIR / "skills" / f"{skill}.zip", skill_files)
    print(package)
    print(archive)


if __name__ == "__main__":
    main()
