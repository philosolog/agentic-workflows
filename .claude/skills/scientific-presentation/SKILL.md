---
name: scientific-presentation
description: Build or revise a timed research talk from verified results, with speaker notes and a rehearsal plan.
argument-hint: "[audience, time budget, source results]"
disable-model-invocation: true
---

Follow `${CLAUDE_SKILL_DIR}/../../../workflows/scientific-presentation.md` for $ARGUMENTS.
Use `${CLAUDE_SKILL_DIR}/../../..` as `<agentic-workflows>`, including
`templates/claim-ledger.csv` and `scripts/claims.py`.
Read the target project's instructions first. Keep outputs there.
Use only checked evidence. Stop at the read-only checkpoint.
