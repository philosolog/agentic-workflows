# Repository checkpoint

Use this workflow to review pending changes, run relevant checks, and, only with the user's explicit authorization, publish a verified checkpoint. `checkpoint` below means `python3 <agentic-workflows>/scripts/checkpoint.py`, which prints a read-only report and never stages, commits, or pushes.

Each stage lists its inputs, its output, and the check that lets the workflow advance.

## 1. Scope

**Inputs.** The target repository and the scope the user asked for, such as one feature, one experiment, or everything pending.

**Do.** Confirm the working directory, current branch, remote destination, and scope. Run `checkpoint --repo <path>` and read its header.

**Output.** One line naming the repository, branch, remote, and scope.

**Advance when** the report's branch and remote match where the user expects the work to go. If they don't, ask before going further.

## 2. Inspect

**Inputs.** The checkpoint report.

**Do.**

1. Inspect tracked changes (`git diff`, `git diff --staged`) and untracked files. The report lists staged, modified, untracked, and conflicted paths, and folds directories with many files into one line; add `--full` to list every path.
2. Review what will be staged for credentials and local artifacts. The report flags file names that look like credentials, secret-like strings (it names the pattern and line, never the value), local artifacts such as `__pycache__`, and large files. Treat flags as prompts to look, not as proof either way.
3. Classify every changed or untracked path as in scope, out of scope, or needing the user's decision. Leave out-of-scope changes alone, including unrelated local edits.
4. If the in-scope changes serve several purposes, draft a commit plan: which paths go into which commit, in what order, and under which subject. [Commit messages and commit boundaries](../references/commit-messages.md) says how to tell and how to order them.

**Output.** The report, plus the classification and, for several logical changes, the commit plan.

**Advance when** every path in the report has a classification and each flagged path is either excluded or explained.

## 3. Verify

**Inputs.** The in-scope changes.

**Do.** Run the smallest checks that cover the changes: the relevant tests, linters, type checks, or builds named in the project's instructions. Record each command and its result. Record any check you could not run and why.

**Output.** A list of commands with their results.

**Advance when** the relevant checks pass, or the user accepts a failing or skipped check knowing which one it is.

## 4. Publish (only if authorized)

**Inputs.** The user's explicit approval for this commit or push. Approval for an earlier checkpoint does not carry over.

**Do.** Stage the matching in-scope files by explicit path (not `git add -A`) and commit them with a message written from the staged diff, following [commit messages and commit boundaries](../references/commit-messages.md). For a commit plan, make the commits in order and run the checks after each. Push to the intended branch and compare its remote commit with the local commit (`git rev-parse HEAD` against `git ls-remote <remote> <branch>`).

**Output.** The commit hash and the remote branch that has it.

**Advance when** the remote commit equals the local commit.

## 5. Report

Report the commit (or that nothing was committed), the checks run and their results, the checks not run, and any files still pending, including flagged and out-of-scope files.
