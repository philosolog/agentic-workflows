# Research write-up

Use this workflow to turn finished experiments or derivations into a document someone else will read: a research note, a report for an advisor, a thesis chapter, or a paper draft. It works in the target project, and every output stays there. `<agentic-workflows>` below means the path to this repository's checkout.

The workflow keeps one rule throughout: a sentence that states a finding must trace to a claim in the ledger, and a claim reaches the document only when its evidence exists and has been checked. Each stage lists the inputs it needs, the output it leaves, and the check that lets the workflow advance.

Conventions used below:

- `DOC` is the write-up directory, `writeup/<slug>/` in the target project, unless the project already has a place for documents. Follow the project's convention when it has one.
- The ledger is `DOC/claims.csv`, copied from [the claim ledger template](../templates/claim-ledger.csv). Its columns and statuses are described in `claims --help`.
- `claims` means `python3 <agentic-workflows>/scripts/claims.py`, run from the target project's root. It needs only the Python standard library.
- The default source format is Typst. Use LaTeX or Word instead when the venue, course, or advisor requires it. A claim is cited with a comment next to the sentence that makes it: `// claim: C3` in Typst, `% claim: C3` in LaTeX.

## 1. Scope

**Inputs.** The user's request. The target project's instructions. The experiment records, notes, or derivations the write-up will draw on.

**Do.**

1. State the reader (advisor, committee, reviewers, yourself in six months), what they already know, and what they should do or believe after reading.
2. State the document type, the venue or course format and its length limit, and the source format.
3. List the sources: each experiment record (`EXP/record.md`), summary, or derivation the document may use. A result that has no record yet goes back to the [numerical experiment](numerical-experiment.md) workflow first.
4. Note any policy on AI assistance from the course, journal, or employer, and follow it. Ask the user if you cannot find one and the document is graded or submitted.
5. Choose `DOC`, copy the ledger template there, and write the scope as a comment block at the top of the main source file.

**Output.** `DOC/claims.csv` (header only) and the main source file with the scope comment.

**Advance when** the reader, purpose, format, sources, and AI policy are written down, and no open question would change which claims the document makes.

## 2. Claims

**Inputs.** The sources listed in stage 1.

**Do.**

1. Write each finding the document might state as one ledger row: a short id (`C1`, `C2`, ...), the claim with its conditions, its scope (problem sizes, parameter ranges, data, assumptions), the evidence paths, and the check that connects them. A claim states one thing that could be wrong.
2. Point evidence at files in the project, relative to its root, with an anchor where it helps: `experiments/2026-12-14-mc/summary.md#table`, `experiments/2026-12-14-mc/results.csv#method=antithetic`, `notes/proof.typ#lemma-2`.
3. Set the status honestly. `supported` means you opened the evidence and it shows the claim within its scope. `unresolved` means the evidence is mixed or too thin. `rejected` means the evidence contradicts it; keep the row so the claim does not creep back in. Everything else stays `proposed`.
4. Compare each claim with its sources' stated uncertainty. Do not widen a scope beyond what was run, drop a failed run, or shrink a spread to make a claim read better.

**Output.** `DOC/claims.csv` with one row per candidate claim.

**Advance when** `claims check DOC/claims.csv` exits 0, and every claim the document needs is `supported` or has a plan to settle it (another experiment, or dropping it).

## 3. Outline

**Inputs.** The ledger.

**Do.**

1. Write the outline in the main source file as headings and one-line section summaries. Make each section summary a statement of what the section shows, not a topic label.
2. Under each section, list the claim ids it will use. Put the motivation and setup before the results that depend on them.
3. Decide where each figure and table goes and which claim it supports. Each figure needs a command in an experiment record that produces it.

**Output.** The outlined main source file.

**Advance when** every `supported` claim is placed in a section or deliberately left out, and no section depends on a claim that is still `proposed` or `unresolved`.

## 4. Draft

**Inputs.** The outline and the ledger.

**Do.**

1. Write the sections in the order that makes the argument easiest to check, usually methods and results before the introduction and conclusion.
2. Put a claim comment next to every sentence that states a finding. Copy numbers from the evidence files, with the same rounding and units, and keep their uncertainty.
3. Define each symbol and term once, before its first use, and keep the notation consistent with the sources.
4. Compile often. For Typst, `typst compile DOC/main.typ`; for LaTeX, the project's build command.

**Output.** The drafted source file and its compiled PDF.

**Advance when** `claims check DOC/claims.csv --doc DOC/main.typ` exits 0, and the document compiles without errors. Add `--strict` when every supported claim must appear in the text.

## 5. Review

**Inputs.** The draft, the ledger, and the sources.

**Do.**

1. Read the compiled PDF, not only the source. Check every number against its evidence file, every figure against the command that made it, and every cross-reference.
2. Check that the abstract or summary states the main result with its scope, and that the conclusion claims nothing the results section does not.
3. List what remains uncertain or untested in the document itself, in the limitations or discussion.
4. Record each error you find and fix in the Corrections section of the affected experiment record, or in a `DOC/corrections.md` for errors in the write-up itself: what was wrong, its cause, what it affected, and whether those outputs were recomputed.

**Output.** The revised draft, the compiled PDF, and the corrections log.

**Advance when** a full read of the PDF finds no untraced number, no claim outside its scope, and no unresolved cross-reference, and `claims check` still exits 0.

## 6. Checkpoint

**Inputs.** The target project's working tree.

**Do.** Follow the [repository checkpoint](repository-checkpoint.md) workflow in the target project. The source files, the ledger, figures that the build needs, and the corrections log usually belong in version control. Build outputs such as the PDF follow the project's convention.

**Output.** A checkpoint report listing the files ready to commit and the checks run.

**Advance when** the user explicitly approves a commit or push. Without that approval, stop here and leave the files uncommitted.
