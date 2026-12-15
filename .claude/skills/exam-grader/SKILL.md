---
name: exam-grader
description: Practise with a past or practice exam in the current project. The student sits it cold with a confidence per problem, fresh graders mark each problem blind against the official solution, the student rules on doubtful grades, and misses become spaced, changed re-attempts. Use when the user asks to take, grade, or review a practice exam.
argument-hint: "[course and exam, e.g. 'CS 177 2025 practice final']"
disable-model-invocation: true
---

Run the exam grader workflow for this request: $ARGUMENTS

The workflow lives in the agentic-workflows playbook, whose root is `${CLAUDE_SKILL_DIR}/../../..`. That Markdown is the single source of truth; this skill only points to it.

1. Read `${CLAUDE_SKILL_DIR}/../../../workflows/exam-grader.md` and follow its seven stages in order. Advance only when a stage's check passes.
2. Copy the templates from `${CLAUDE_SKILL_DIR}/../../../templates/` as stage 1 says. The grader prompt is `${CLAUDE_SKILL_DIR}/../../../templates/grader-prompt.md`; `exams packet` adds it for you.
3. Run the helper as `python3 "${CLAUDE_SKILL_DIR}/../../../scripts/exams.py"` from the target project's root.

Rules for this run:

- The target project is the current working directory. Read its instructions first. Never use this on graded work or where the course forbids AI help.
- Give no hint or solution during the attempt, and do not open `key/` before stage 4.
- Graders are fresh contexts that see one packet each. They never see confidence, the student's comments, or another grader's reply.
- An LLM grade is a draft. Flagged problems are settled by the student, not by you.
- Write every output inside the target project. Never write exams, solutions, grades, or transcripts into the playbook.
- Do not commit or push. Stage 7 ends with a checkpoint report; publishing needs the user's explicit approval for that action.
