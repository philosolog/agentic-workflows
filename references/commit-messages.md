# Commit messages and commit boundaries

The [repository checkpoint](../workflows/repository-checkpoint.md) workflow opens this file twice: in stage 2 to divide pending work, and in stage 4 to write the messages. Nothing here authorizes a commit; stage 4 still needs the user's approval.

The project's own conventions come first. Look at recent subjects with `git log --no-merges --oneline -20 -- <paths>` and at any contributor guide or commit template. Use the defaults below where the project is silent.

## Dividing the work

Name the purpose of each pending hunk in a few words. Hunks that share a purpose belong together, however many files they touch. Hunks with different purposes belong apart, even inside one file.

Then test the division:

| Question | If the answer is no |
| --- | --- |
| Could this commit be undone later without losing unrelated work? | Split it. |
| Do the project's checks pass with only this commit and the earlier ones applied? | Reorder, or merge it with the commit it needs. |
| Can a reviewer see the behavior change without searching through moved or reformatted lines? | Put the mechanical edits in an earlier commit. |
| Is the test for a fix in the same commit as the fix? | Move the test. |

For numerical work, commit the code before the results it produced, so that the experiment record can name a revision that already exists.

Show the user the plan before staging: for every commit, the subject, the paths or hunks, and any earlier commit it relies on.

## Writing the message

Write for someone who finds the commit in a few years and has only the repository. Answer these questions, and leave out any whose answer the diff already makes plain:

- **What happens without this change?** Describe the faulty or missing behavior in the present tense, with the input or condition that triggers it. Quote the decisive line of an error message, because people search for it.
- **Why this approach?** Give the reason, and any obvious alternative that was rejected.
- **What does it cost?** Mention new limits, slower paths and compatibility breaks. Back a performance or accuracy claim with before and after figures and the setup that produced them.

The first line is a title: a short command such as "Reject empty seed lists", with no full stop. Git's documentation suggests 50 characters; treat that as a target, not a reason to be vague. Leave a blank line after it and wrap the body at about 72 columns, but never break a command, path or URL.

To cite an earlier commit, paste the output of `git show -s --pretty=reference <commit>`, which gives the hash, title and date together. Summarize any outside discussion instead of relying on a link to it.

State only what the diff, a command you ran, or the user supports. That covers test results, issue numbers and reviewers. Add trailers when the project or user asks for them, and leave `Signed-off-by` to the person making that certification.

## Making the commit

1. Stage the planned paths by name, then read `git diff --cached`. If it holds anything outside the plan, unstage it.
2. Run `git diff --cached --check` to catch whitespace errors and leftover conflict markers.
3. Save the message in a temporary file outside the repository and pass it with `git commit -F <file>`, so the shell cannot alter it.
4. If a hook rejects the commit, show its output and check whether it modified files. Bypass it only on the user's instruction.
5. Give the user the new hash and `git show --stat` for it.

## Sources

- Git project, [Submitting Patches](https://git-scm.com/docs/SubmittingPatches) and [git-commit](https://git-scm.com/docs/git-commit)
- Linux kernel, [Submitting patches](https://docs.kernel.org/process/submitting-patches.html)

An earlier version of this file followed the commit-writing guidance in [johanvx/agentic](https://github.com/johanvx/agentic) closely, in places almost word for word. This version was rewritten from the sources above.
