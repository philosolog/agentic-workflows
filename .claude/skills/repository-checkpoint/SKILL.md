---
name: repository-checkpoint
description: Review the current repository's pending changes, flag credentials and local artifacts, run the relevant checks, and report the files ready to commit. Commits or pushes only with the user's explicit approval.
argument-hint: "[scope, e.g. 'the solver refactor']"
disable-model-invocation: true
---

Run the repository checkpoint workflow. Scope: $ARGUMENTS

The workflow lives in the agentic-workflows playbook, whose root is `${CLAUDE_SKILL_DIR}/../../..`. That Markdown is the single source of truth; this skill only points to it.

1. Read `${CLAUDE_SKILL_DIR}/../../../workflows/repository-checkpoint.md` and follow its stages in order.
2. Produce the report with `python3 "${CLAUDE_SKILL_DIR}/../../../scripts/checkpoint.py" --repo .` from the target repository. It is read-only.

Rules for this run:

- The target repository is the current working directory. Follow its instructions where they differ from the workflow.
- Leave unrelated local changes alone, and never discard or overwrite them.
- Stop after the report (stage 5) unless the user has explicitly approved this commit or push in the current conversation. Approval for an earlier checkpoint does not carry over.
