"""Build the local Codex plugin and an upload archive for ChatGPT."""

import argparse
import json
from pathlib import Path
from zipfile import ZIP_DEFLATED, ZipFile, ZipInfo

ROOT = Path(__file__).resolve().parents[1]
PACKAGE_DIR = ROOT / ".openai-package"
POLICY = "policy:\n  products: [CHAT, CODEX]\n  allow_implicit_invocation: false\n"
HELPERS = ("checkpoint.py", "claims.py", "trials.py")


def package_files():
    claude = json.loads((ROOT / ".claude-plugin/plugin.json").read_text(encoding="utf-8"))
    manifest = {
        "$schema": "https://agent-plugins.org/schemas/1.0.0/plugin.schema.json",
        "name": claude["name"],
        "version": claude["version"],
        "description": "Private workflows for repository checkpoints, numerical experiments, and research write-ups.",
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
    return manifest["name"], files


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

    archive.parent.mkdir(parents=True, exist_ok=True)
    with ZipFile(archive, "w") as bundle:
        for relative, content in sorted(files.items()):
            bundle.writestr(ZipInfo(relative), content, compress_type=ZIP_DEFLATED)
    print(package)
    print(archive)


if __name__ == "__main__":
    main()
