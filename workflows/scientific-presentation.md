# Scientific presentation

Build or revise a timed research talk from verified results, with speaker notes and a rehearsal plan. For a new comparison, first use [numerical experiment](numerical-experiment.md). For a manuscript, use [research write-up](research-writeup.md). In critique mode report issues by slide without editing the source.

| Name | Meaning |
| --- | --- |
| D | `talks/<slug>/` in the target project |
| claims | `python3 <agentic-workflows>/scripts/claims.py` from the project root |

## 1. Brief

**Inputs.** Request, project instructions, venue rules and available evidence.

**Do.**

1. Record the audience's background, the question they should be able to answer and one takeaway.
2. Separate speaking time from questions. Record the display ratio, delivery language and whether a handout is required.
3. Prefer Typst unless the venue requires another format. Mark assumed settings provisional. Ask before changing the research question or using paid resources.

**Output.** `D/plan.md` with brief, sources and constraints.

**Advance when** the speaking budget is positive and excludes reserved Q&A and the source files open.

## 2. Evidence

**Inputs.** Brief, derivations, experiment records and any existing ledger.

**Do.**

1. Create `D/claims.csv` from the [template](../templates/claim-ledger.csv) or a copy of the relevant rows. Preserve existing IDs and leave the original intact.
2. Open each source. Check assumptions, denominators, work budgets and uncertainty. Separate proved bounds from observed rates. Omit unsupported findings and record gaps.
3. Map each slide in the plan to a message, claim IDs and a proof step or figure. Record the generating command for each data plot.

**Output.** Local ledger and evidence map in `D/plan.md`.

**Advance when** `claims check D/claims.csv` exits 0 and every planned finding has supported evidence.

## 3. Compose

**Inputs.** Evidence map and venue constraints.

**Do.**

1. Assign seconds to each main slide, including transitions. Lead with the problem and end with the answer and its scope. Move optional proofs to a labeled backup section.
2. Give each result slide a sentence headline and show the evidence underneath. Define notation before use. Split dense derivations where the mathematical idea changes.
3. Write speaker notes keyed to slide numbers in the source or plan. Include the transition, assumptions and a likely audience question. Keep the main argument independent of backup slides.
4. Sum the timed segments. Cut secondary material first if over budget. Label estimates separately from measured rehearsal times.
5. Put `// claim: C1` with the appropriate ID beside each finding, including captions and notes. For formats without comments use a companion Markdown transcript with the same markers and check that file.

**Output.** `D/main.typ` or venue source, updated plan and any transcript.

**Advance when** the main slides fit the budget and each has notes and the evidence map covers all findings.

## 4. Review

**Inputs.** Source, plan and local ledger.

**Do.**

1. Run `typst compile D/main.typ D/main.pdf` or the equivalent build. Run `pdfinfo D/main.pdf` and `pdftoppm -scale-to 1600 -png D/main.pdf D/review`.
2. Inspect every rendered slide at projection scale. Check page order, equation breaks, plot legends and visible backup boundaries. Walk through the notes, record estimated or measured duration and recheck the budget.
3. Compare visible values and qualifications against the evidence. Run `claims check D/claims.csv --doc D/main.typ --strict`, substituting the transcript if needed. Include additional annotated files with repeated `--doc`.
4. Log defects, fixes and untested conditions. Rebuild and repeat affected checks after edits.

**Output.** PDF and `D/review.md` with commands, results and remaining limitations.

**Advance when** the build and strict check pass, timing fits, and every rendered page has been inspected. Report blocked checks explicitly.

## 5. Checkpoint

**Inputs.** Project changes and review record.

**Do.**

1. Follow [repository checkpoint](repository-checkpoint.md) through inspection and verification. Separate editable sources from generated previews.
2. Return the source, PDF and review status. Leave deletion, commits, pushes and submission to explicit user authorization.

**Output.** Read-only checkpoint report in the response.

**Advance when** every changed path is classified and the report names any pending checks.

Inspired by [johanvx/agentic's scientific presentation guidance](https://github.com/johanvx/agentic/tree/main/skills/scientific-presentation). Written independently for this playbook.
