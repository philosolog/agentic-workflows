# Commit writing

Draft Git messages and logical commit splits from the actual diff without changing the index. For staging or publishing use [repository checkpoint](repository-checkpoint.md) with explicit authorization.

| Term | Meaning |
| --- | --- |
| Project | Current target repository or working directory |
| Outputs | Response by default, project files only when requested |

## 1. Identify

**Inputs.** Repository, requested range and project conventions.

**Do.**

1. Inspect `git status --short`, `git diff --cached`, `git diff` and recent subjects if history exists. Inspect requested untracked files safely.
2. Default to the staged patch when present. Identify excluded edits, conflicts and potentially sensitive paths. Stop if the candidate is empty.

**Output.** Candidate scope and exclusions in the response.

**Advance when** each included hunk belongs to the requested scope.

## 2. Group

**Inputs.** Candidate patch and dependencies.

**Do.**

1. Separate changes that can be reverted independently. Pair tests with behavior and name hunk boundaries for shared files.
2. Order prerequisites first. Explain any generated outputs and exclude unrelated edits.

**Output.** Ordered paths and hunk plan.

**Advance when** each candidate hunk appears exactly once.

## 3. Draft

**Inputs.** Plan and repository style.

**Do.**

1. Write an imperative subject per group. Explain the observed problem, reason for the fix and compatibility effects. Follow local prefixes and length limits.
2. Check every assertion against the patch. Distinguish tests run from suggested checks. Recheck status and staged diff without staging.

**Output.** Copyable messages and verification notes.

**Advance when** messages match the candidate and any concurrent changes are disclosed.

Original workflow inspired by [johanvx/agentic](https://github.com/johanvx/agentic/tree/main/skills/commit-writing).
