---
name: numerical-experiment
description: Run a reproducible numerical experiment in the current project, from intake and planning through a smoke test, resumable runs, review, and a checkpoint report. Use when the user asks to reproduce a result or compare numerical methods under a shared protocol.
argument-hint: "[what to compare or reproduce]"
disable-model-invocation: true
---

Run the numerical experiment workflow for this request: $ARGUMENTS

The workflow lives in the agentic-workflows playbook, whose root is `${CLAUDE_SKILL_DIR}/../../..`. That Markdown is the single source of truth; this skill only points to it.

1. Read `${CLAUDE_SKILL_DIR}/../../../workflows/numerical-experiment.md` and follow its six stages in order. Advance only when a stage's check passes.
2. Read `${CLAUDE_SKILL_DIR}/../../../references/run-protocol.md` before writing a plan.
3. Copy `${CLAUDE_SKILL_DIR}/../../../templates/experiment-record.md` into the experiment directory and fill it in as you go.
4. Wherever the workflow says `<agentic-workflows>`, use the playbook root above. Run the helper as `python3 "${CLAUDE_SKILL_DIR}/../../../scripts/trials.py"` from the target project's root.

Rules for this run:

- The target project is the current working directory. Read its instructions first and follow them where they differ from the workflow.
- Write every output inside the target project. Never write experiment outputs, credentials, private data, or transcripts into the playbook.
- Ask the user only when a missing decision materially changes the experiment. Record other defaults as `Assumed: ...`.
- Do not commit or push. Stage 6 ends with a checkpoint report; publishing needs the user's explicit approval for that action.
