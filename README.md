# Agentic Workflows

Private playbook for recurring software and numerical research tasks. Open the target project first, read its `AGENTS.md`, then point your agent to the workflow you want it to use.

| Workflow | Use when |
| --- | --- |
| [Repository checkpoint](workflows/repository-checkpoint.md) | Review pending changes, run relevant checks, or publish a verified checkpoint. |
| [Numerical experiment](workflows/numerical-experiment.md) | Reproduce a result or compare numerical methods under a shared protocol. |
| [Research write-up](workflows/research-writeup.md) | Turn finished experiments or derivations into a note, report, or paper (Typst by default), with every finding tied to checked evidence. |
| [Scientific poster](workflows/scientific-poster.md) | Prepare a research poster and verify its final dimensions and evidence. |
| [Scientific presentation](workflows/scientific-presentation.md) | Build a timed talk with speaker notes and checked claims. |
| [Paper](workflows/paper.md) | Resume a research manuscript from its first unresolved question through evidence review and a submission audit. |
| [Scientific writing](workflows/scientific-writing.md) | Edit technical prose while preserving mathematical meaning, qualifications and citations. |
| [Commit writing](workflows/commit-writing.md) | Draft Git messages and logical commit splits from the actual diff without changing the index. |
| [tmux](workflows/tmux.md) | Inspect a specific terminal pane or monitor an authorized long-running job safely. |
| [uv](workflows/uv.md) | Run Python projects and standalone scripts reproducibly with uv and controlled lockfile changes. |
| [Exam grader](workflows/exam-grader.md) | Sit a past or practice exam cold, have fresh graders mark it blind against the official solution, and turn misses into spaced re-attempts. |
| [Experiment record](templates/experiment-record.md) | Record enough detail to rerun an experiment and interpret its outcome. |
| [Claim ledger](templates/claim-ledger.csv) | List the findings a write-up states, with their evidence and the check behind each. |

Example prompt: “Use the numerical experiment workflow to compare these two samplers. Work in the current project and record the exact run commands.”

Keep this repository focused on reusable instructions and templates. Store project-specific results in the project that produced them. Review new files for credentials, private data, and transcripts before committing.

## Layout

The Markdown under `workflows/`, `references/` and `templates/` is the single source of truth. Everything else points at it.

| Path | Role |
| --- | --- |
| `workflows/*.md` | The workflows. Each stage lists its inputs, what to do, the output it leaves, and the check that lets the workflow advance. |
| `references/run-protocol.md` | Plan file format, per-run record fields, and resume rules used by the numerical workflow. |
| `references/python-environments.md` | Toolchains, `uv`, recording the environment, and sources of run-to-run variation. |
| `references/commit-messages.md` | How the checkpoint workflow splits and words commits. |
| `references/exam-grading-evidence.md` | The learning-science and LLM-grading findings behind each exam grader rule, with sources. |
| `references/writing-workflows.md` | How to add a workflow, helper, entry point and tests to this repository. |
| `templates/experiment-record.md` | Record to copy into each experiment directory and fill in stage by stage. |
| `templates/claim-ledger.csv` | Ledger to copy into each write-up directory. |
| `templates/exam-meta.csv`, `exam-grades.csv`, `error-log.csv`, `grader-prompt.md` | Files the exam grader copies into each exam directory, and the prompt every grader receives. |
| `scripts/trials.py` | Standard-library helper that plans, runs, resumes, checks, exports and summarizes trials, and snapshots the environment. |
| `scripts/claims.py` | Checks a claim ledger, and the claims a Typst or LaTeX document cites, against the evidence files. |
| `scripts/exams.py` | Checks each exam stage, builds blinded grader packets, combines grader scores, tracks confidence calibration, and lists due re-attempts. |
| `scripts/checkpoint.py` | Read-only report of a repository's pending changes, with flags for likely credentials and local artifacts. |
| `.claude/skills/*/SKILL.md` | Thin Claude Code entry points. They name the workflow to read and add no workflow logic. |
| `.claude-plugin/plugin.json` | Lets the same skills load as a plugin. |
| `.mcp.json` | MCP servers the plugin starts. See [MCP servers](#mcp-servers). |
| `tests/` | Unit tests for the helpers and the entry points. |

## Use from Claude Code

Start Claude Code in the target project and add this checkout for the session. Nothing is installed globally.

```sh
cd <target-project>
claude --add-dir <agentic-workflows>
```

Then invoke a workflow:

```text
/numerical-experiment compare plain and antithetic Monte Carlo on the test integral
/repository-checkpoint the changes for the sampler comparison
/paper resume the convergence paper from existing proofs
/scientific-writing tighten the abstract without changing the theorem
/commit-writing split the sampler and documentation changes
/tmux inspect the named training pane without interrupting it
/uv run the locked test suite without updating dependencies
/scientific-poster A0 portrait from the verified regression results
/scientific-presentation 10-minute group talk including 2 minutes for questions
/research-writeup a 3-page Typst note for my advisor on the sampler comparison
/exam-grader CS 177 2025 practice final
```

`--add-dir` loads skills from `<agentic-workflows>/.claude/skills/` and gives the session read access to the playbook. Inside a running session, `/add-dir <agentic-workflows>` does the same; run `/reload-skills` if the commands do not appear. If the target project has a skill with the same name, Claude Code prefixes the added one, for example `/agentic-workflows:numerical-experiment`.

Alternatively, load the checkout as a plugin for one session. The commands are then namespaced:

```sh
claude --plugin-dir <agentic-workflows>
# /agentic-workflows:numerical-experiment ...
# /agentic-workflows:repository-checkpoint ...
# /agentic-workflows:research-writeup ...
# /agentic-workflows:exam-grader ...
```

All skills set `disable-model-invocation: true`, so they run only when you invoke them.

## MCP servers

`.mcp.json` adds one MCP server to the plugin:

| Server | What it does |
| --- | --- |
| `uci-soc` | Reads UCI's official Schedule of Classes, General Catalogue and enforced-prerequisite pages: open sections, seats, waitlists, finals, schedule clashes. Source: the private repo `philosolog/uci-soc-mcp`, pinned to a commit in `.mcp.json`. |

It loads when the checkout is used as a plugin (`claude --plugin-dir <agentic-workflows>`), or when Claude Code is started inside this checkout. `--add-dir` loads skills only, not MCP servers. The server runs through `uvx`, which fetches the repo with your Git credentials, so you need [uv](https://docs.astral.sh/uv/) and read access to `philosolog/uci-soc-mcp`. To check it against UCI's live sites:

```sh
uvx --from git+https://github.com/philosolog/uci-soc-mcp@7c14a6f47ab3c59dff02b56fd58d3b36d5a2ca7d uci-soc-mcp --selfcheck
```

The Codex and ChatGPT package does not include MCP servers.

## Use from Codex or ChatGPT

Build the OpenAI package from the playbook checkout:

```sh
python3 scripts/package_openai.py
```

The command writes a local plugin and plugin ZIP under `.openai-package/`,
plus individual upload archives under `.openai-package/skills/`.
Each skill bundles the canonical playbook, so the installed copy works without
access to this private repository. Only files Git tracks are bundled. Rebuild
after changing the playbook.

For Codex CLI, run these commands from the playbook checkout, then start a new
session in the target project:

```sh
codex plugin marketplace add .
codex plugin add agentic-workflows@philosolog-workflows
```

In ChatGPT desktop, open this checkout as a project and install **Agentic
Workflows** from the **Philosolog Workflows** marketplace. In ChatGPT web,
upload `.openai-package/agentic-workflows.zip` from **Admin console → Plugins →
Add → Upload plugin** if your workspace permits plugin uploads. See [OpenAI's
plugin upload instructions](https://help.openai.com/en/articles/20001256-plugins-in-chatgpt).
For personal skills, upload the individual ZIPs from **Plugins → Skills →
Add skill → Upload from your computer**. If ChatGPT cannot access the bundled
Python files directly, the skills include Markdown copies with hashes for
reconstructing the same scripts in the execution sandbox.

Explicitly request a skill by name. In Codex, select it with the
`$` skill picker. For example, “Use the numerical-experiment skill to compare
plain and antithetic Monte Carlo on this integral.” Make the target project
files available in ChatGPT before invoking a workflow. Git operations, Typst
compilation, and trial commands need the relevant runtime and project access.

## Use from other agents

Point the agent at the workflow file and tell it where the helpers are:

> Read `<agentic-workflows>/workflows/numerical-experiment.md` and follow it in this project. Run the helper as `python3 <agentic-workflows>/scripts/trials.py`. Keep all outputs in this project and do not commit.

The helpers use only the Python 3 standard library (tested with Python 3.11 to 3.14). Run them from the target project's root. On Windows, where `python3` may be missing or open the Microsoft Store, use `py -3` or `python` instead, also inside a plan's `command`:

```sh
python3 <agentic-workflows>/scripts/trials.py --help
python3 <agentic-workflows>/scripts/checkpoint.py --repo .
python3 <agentic-workflows>/scripts/claims.py check writeup/<slug>/claims.csv --doc writeup/<slug>/main.typ
```

## Checks for this repository

```sh
python3 -m unittest discover -s tests
claude plugin validate .
```

To add a workflow, follow [Writing a new workflow](references/writing-workflows.md).

## Credits

The research write-up workflow, the claim ledger, the commit-message guidance, the Python environment guidance, and the guide to writing workflows were prompted by ideas in [johanvx/agentic](https://github.com/johanvx/agentic). That repository has no license, so nothing is copied from it; the text and code here are original.
