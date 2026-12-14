# Writing a new workflow

Use this when a task you repeat deserves its own workflow in this repository. Keep the bar high: a workflow earns its place when the same mistakes recur without it, not when a task is merely common.

## Before you write

- Write down two or three real requests the workflow should handle, and one it should refuse or hand off. Test the draft against them.
- Check the existing workflows first. A new stage or reference in an existing workflow is often better than a new workflow.
- Decide what the agent cannot get right without help. Put only that in the workflow. The agent already knows how to write Python or Typst; it does not know your stopping rules, file layout, or when to ask you.

## Shape

A workflow is one Markdown file in `workflows/`, with numbered stages under `## N. Name` headings. Each stage has four parts, in this order:

| Part | Holds |
| --- | --- |
| `**Inputs.**` | What the stage reads: files from earlier stages, the user's request, project instructions. |
| `**Do.**` | Numbered steps. One action per step, in the imperative. |
| `**Output.**` | The files or record sections the stage leaves behind, by path. |
| `**Advance when**` | A check that names a command and its expected result, or an observable fact about a file. "Looks good" is not a check. |

Open the file with a short paragraph on when to use it and when not to, and a table of the names it uses (directories, helper commands). End with a stage that leaves the project in a reviewable state, usually by linking the [repository checkpoint](../workflows/repository-checkpoint.md) workflow.

Put long reference material (file formats, command tables, style guidance) in `references/`, and fill-in files in `templates/`, then link them from the stage that needs them. A workflow file that a reader cannot scan in a minute is too long.

## Decisions that stay with the user

Name them in the stage where they come up: committing, pushing, publishing, deleting outputs, spending money or quota, and any change to the question being answered. A workflow never grants permission for these.

## Helpers

Write a helper in `scripts/` only for work that is mechanical and error-prone by hand, such as resuming runs or cross-checking a ledger. Helpers:

- use the Python standard library only, so they run in any project;
- take paths as arguments and write only where told;
- exit 0 on success, 1 when the check finds problems, and 2 on bad input;
- print relative paths and one line per finding, so an agent can quote them.

## Entry points

Add `.claude/skills/<workflow-name>/SKILL.md` with `name`, `description`, `argument-hint` and `disable-model-invocation: true`. The body names the workflow file, templates and helpers through `${CLAUDE_SKILL_DIR}/../../..`, restates the few rules that must never be skipped, and stays under 40 lines. It copies no steps from the workflow.


Run `python3 scripts/package_openai.py` to build matching Codex and ChatGPT
skills. The packager uses each workflow filename and the corresponding Claude
skill description. Add any new Python helper needed at runtime to the
packager's helper list.

## Tests and checks

- Add unit tests for every helper in `tests/`, covering the passing case and each kind of problem it reports.
- `tests/test_entry_points.py` checks every skill and every workflow's stage parts automatically. Add the new workflow's stage headings to its list there.
- Run `python3 -m unittest discover -s tests` and `claude plugin validate .`.
- Try the workflow once end to end on a scratch project before you rely on it, and fix what the run shows.

## Credit

When a workflow was prompted by someone else's material, say so in a closing line with a link. Copy text or code only when its license allows it, and say which license.

The habit of writing evaluation requests before the skill itself was prompted by the skill-development guidance in [johanvx/agentic](https://github.com/johanvx/agentic); the text is original to this repository.
