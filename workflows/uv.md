# uv

Run Python projects and standalone scripts reproducibly with uv and controlled lockfile changes. Follow the existing toolchain and [Python environment guidance](../references/python-environments.md). Avoid migrating projects implicitly.

| Term | Meaning |
| --- | --- |
| Project | Current target repository or working directory |
| Outputs | Response by default, project files only when requested |

## 1. Classify

**Inputs.** Project root, requested command and environment constraints.

**Do.**

1. Check `uv --version`, `pyproject.toml`, workspace membership, `uv.lock`, `.python-version` and script metadata. Inspect Git status.
2. Choose locked project, standalone script or authorized dependency edit. Respect other package managers. Flag untrusted build hooks and incompatible Python constraints.

**Output.** Execution mode and interpreter requirements.

**Advance when** the intended environment and allowed mutations are explicit.

## 2. Prepare

**Inputs.** Mode, manifests and Python requirements.

**Do.**

1. For locked projects run `uv lock --check`. Stop on drift. Use an isolated `UV_PROJECT_ENVIRONMENT` for disposable checks. Avoid exact sync into a shared environment.
2. For requested edits use `uv add` or `uv remove` with the appropriate group. Inspect manifest and lock diffs. Avoid broad upgrades. For standalone scripts review inline dependencies first.

**Output.** Checked lock or reviewed dependency diff and environment choice.

**Advance when** no unintended dependency change is pending.

## 3. Run

**Inputs.** Verified mode and requested target.

**Do.**

1. Use `uv run --locked python -m unittest discover -s tests` for a locked unittest project or substitute the project command. For an independent script use `uv run --no-project script.py`.
2. Record interpreter version, command and exit code. Separate dependency failures from test failures. Avoid exposing index credentials.

**Output.** Run summary in the response.

**Advance when** the target ran or the exact blocker is recorded.

## 4. Review

**Inputs.** Initial state and command output.

**Do.**

1. Compare final status and manifest diffs with the baseline. Recheck the lock after approved edits. Preserve unrelated changes.
2. Give a rerun command and any platform caveats. Use [repository checkpoint](repository-checkpoint.md) for a read-only review of intentional edits.

**Output.** Reproduction instructions and change summary.

**Advance when** each mutation is accounted for and failed checks remain visible.

Original workflow inspired by [johanvx/agentic](https://github.com/johanvx/agentic/tree/main/skills/uv).
