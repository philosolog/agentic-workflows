---
name: scientific-poster
description: Build or revise a research poster from verified results, with physical size and reading-distance checks.
argument-hint: "[venue, dimensions, source results]"
disable-model-invocation: true
---

Follow `${CLAUDE_SKILL_DIR}/../../../workflows/scientific-poster.md` for $ARGUMENTS.
Use `${CLAUDE_SKILL_DIR}/../../..` as `<agentic-workflows>`, including
`templates/claim-ledger.csv` and `scripts/claims.py`.
Read the target project's instructions first. Keep outputs there.
Use only checked evidence. Stop at the read-only checkpoint.
