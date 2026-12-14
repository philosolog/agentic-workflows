# Agent instructions

- Treat workflows as opt-in. Follow the user's current request and the target project's instructions.
- Read existing files before editing. Search for callers before changing a function.
- Replace machine-specific paths in reusable guidance with clear project-relative paths or placeholders.
- Keep claims about checks tied to commands and observed results.
- Require user authorization before publishing project changes.
- Keep workflow logic in `workflows/`, `references/` and `templates/`. Entry points under `.claude/` only name the file to read; do not copy steps into them.
- Give each workflow stage inputs, an output, and an advance check that names a command or an observable result.
- Keep `scripts/` to the Python standard library so the helpers run in any target project.
- Never add experiment outputs, credentials, private datasets, or transcripts to this repository.
- Run `python3 -m unittest discover -s tests` after changing `scripts/`, `.claude/`, or workflow stage headings.
- Follow `references/writing-workflows.md` when adding a workflow, helper, or entry point.
