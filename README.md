# Agentic Workflows

Private playbook for recurring software and numerical research tasks. Open the target project first, read its `AGENTS.md`, then point your agent to the workflow you want it to use.

| Workflow | Use when |
| --- | --- |
| [Repository checkpoint](workflows/repository-checkpoint.md) | Review pending changes, run relevant checks, or publish a verified checkpoint. |
| [Numerical experiment](workflows/numerical-experiment.md) | Reproduce a result or compare numerical methods under a shared protocol. |
| [Experiment record](templates/experiment-record.md) | Record enough detail to rerun an experiment and interpret its outcome. |

Example prompt: “Use the numerical experiment workflow to compare these two samplers. Work in the current project and record the exact run commands.”

Keep this repository focused on reusable instructions and templates. Store project-specific results in the project that produced them. Review new files for credentials, private data, and transcripts before committing.

## Layout

The Markdown under `workflows/`, `references/` and `templates/` is the single source of truth. Everything else points at it.

| Path | Role |
| --- | --- |
| `workflows/*.md` | The workflows. Each stage lists its inputs, what to do, the output it leaves, and the check that lets the workflow advance. |
| `references/run-protocol.md` | Plan file format, per-run record fields, and resume rules used by the numerical workflow. |
| `templates/experiment-record.md` | Record to copy into each experiment directory and fill in stage by stage. |
| `scripts/trials.py` | Standard-library helper that plans, runs, resumes, checks, exports and summarizes trials. |
| `scripts/checkpoint.py` | Read-only report of a repository's pending changes, with flags for likely credentials and local artifacts. |
| `.claude/skills/*/SKILL.md` | Thin Claude Code entry points. They name the workflow to read and add no workflow logic. |
| `.claude-plugin/plugin.json` | Lets the same skills load as a plugin. |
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
```

`--add-dir` loads skills from `<agentic-workflows>/.claude/skills/` and gives the session read access to the playbook. Inside a running session, `/add-dir <agentic-workflows>` does the same; run `/reload-skills` if the commands do not appear. If the target project has a skill with the same name, Claude Code prefixes the added one, for example `/agentic-workflows:numerical-experiment`.

Alternatively, load the checkout as a plugin for one session. The commands are then namespaced:

```sh
claude --plugin-dir <agentic-workflows>
# /agentic-workflows:numerical-experiment ...
# /agentic-workflows:repository-checkpoint ...
```

Both skills set `disable-model-invocation: true`, so they run only when you invoke them.

## Use from other agents

Point the agent at the workflow file and tell it where the helpers are:

> Read `<agentic-workflows>/workflows/numerical-experiment.md` and follow it in this project. Run the helper as `python3 <agentic-workflows>/scripts/trials.py`. Keep all outputs in this project and do not commit.

The helpers use only the Python 3 standard library (tested with Python 3.11 to 3.13). Run them from the target project's root:

```sh
python3 <agentic-workflows>/scripts/trials.py --help
python3 <agentic-workflows>/scripts/checkpoint.py --repo .
```

## Checks for this repository

```sh
python3 -m unittest discover -s tests
claude plugin validate .
```
