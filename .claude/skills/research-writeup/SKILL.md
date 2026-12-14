---
name: research-writeup
description: Turn finished experiments or derivations in the current project into a research note, report, or paper draft (Typst by default), with a claim ledger that ties every stated finding to checked evidence. Use when the user asks to write up results.
argument-hint: "[document and audience, e.g. 'a 3-page note for my advisor on the sampler comparison']"
disable-model-invocation: true
---

Run the research write-up workflow for this request: $ARGUMENTS

The workflow lives in the agentic-workflows playbook, whose root is `${CLAUDE_SKILL_DIR}/../../..`. That Markdown is the single source of truth; this skill only points to it.

1. Read `${CLAUDE_SKILL_DIR}/../../../workflows/research-writeup.md` and follow its six stages in order. Advance only when a stage's check passes.
2. Copy `${CLAUDE_SKILL_DIR}/../../../templates/claim-ledger.csv` into the write-up directory and fill it in as you go.
3. Run the checker as `python3 "${CLAUDE_SKILL_DIR}/../../../scripts/claims.py"` from the target project's root.

Rules for this run:

- The target project is the current working directory. Read its instructions first and follow them where they differ from the workflow.
- Write every output inside the target project. Never write drafts, data, or transcripts into the playbook.
- Never invent a number, citation, or result. A sentence that states a finding needs a supported claim behind it.
- Do not commit or push. Stage 6 ends with a checkpoint report; publishing needs the user's explicit approval for that action.
