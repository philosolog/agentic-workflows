# Commit messages and commit boundaries

The [repository checkpoint](../workflows/repository-checkpoint.md) workflow uses this reference in stage 2, when it groups changes, and in stage 4, when it writes the message. It applies only after the user has approved a commit.

## One change per commit

A commit should do one thing that a reader can understand, justify, and revert on its own. Group by purpose, not by file: a rename across twenty files is one commit, and a bug fix plus a new option in the same file is two.

Signs that the pending changes are more than one commit:

- The subject line needs "and".
- A behavior change sits next to formatting, a refactor, or a file move.
- An experiment's results sit next to a change to the code that produced them. Commit the code first, then the results that name that commit as their revision.

When the changes are several commits, propose an ordered plan before staging anything: each commit's paths, its subject line, and what it depends on. Order it so each commit builds and passes the project's tests on its own. Keep tests with the behavior they cover and generated files with their source.

## Subject line

- Follow the repository's existing style. Read `git log --oneline -15` and any `CONTRIBUTING.md` or commit template. If there is no history or convention, use a plain imperative summary, or Conventional Commits (`fix(solver): ...`) when the user prefers it.
- Write it in the imperative ("Add", "Fix", "Remove"), as an instruction to the codebase.
- Say what changes specifically enough to tell it apart from its neighbors in `git log --oneline`. "Update code" and "Fix bug" say nothing.
- Aim for 50 characters, and stay under 72. No trailing period.

## Body

Add a body when the reason or the consequences are not obvious from the subject and the diff. Wrap it at 72 characters, except for paths, commands, URLs, and quoted errors.

1. **Why.** What was wrong or missing, and when it shows up.
2. **What.** What the change does, in plain language, in enough detail to check against the diff.
3. **Consequences.** Who or what it affects, what gets slower or harder, and known limitations. For a claimed speedup or accuracy gain, give the measured numbers and the baseline.

For a fix to a crash or failing check, include a trimmed copy of the error so it can be found by searching. Refer to another commit by at least 12 characters of its hash and its subject. Keep the message self-contained: "as discussed" or "see chat" means nothing in `git log`.

## Trailers

Add only the trailers the repository requires or the user or session asks for, such as a co-author or `Fixes:` line. Never write a `Signed-off-by:` line for a person; it certifies the change's origin, and only that person can make that statement. Never invent issue numbers, reviewer names, or test results.

## Writing and committing

1. Stage the planned paths explicitly. Never use `git add -A`, `git add .`, or `git commit -a`.
2. Read `git diff --cached --stat` and `git diff --cached`. Run `git diff --cached --check` for whitespace errors. Draft the message from what is actually staged.
3. Write the message to a file outside the repository and commit with `git commit -F <file>`. This avoids shell quoting problems.
4. If a hook fails, report it and look at what the hook changed before retrying. Do not skip hooks unless the user says to.
5. Report the commit hash and the files it contains.

The ideas here were prompted by the commit-writing guidance in [johanvx/agentic](https://github.com/johanvx/agentic); the text is original to this repository.
