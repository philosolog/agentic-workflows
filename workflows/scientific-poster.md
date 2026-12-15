# Scientific poster

Build or revise a research poster from verified results, with physical size and reading-distance checks. For a new comparison, first use [numerical experiment](numerical-experiment.md). For a manuscript, use [research write-up](research-writeup.md). In critique mode report issues by panel without editing the source.

| Name | Meaning |
| --- | --- |
| D | `posters/<slug>/` in the target project |
| claims | `python3 <agentic-workflows>/scripts/claims.py` from the project root |

## 1. Brief

**Inputs.** Request, project instructions, venue rules and available evidence.

**Do.**

1. Record the audience's background, the question they should be able to answer and one takeaway.
2. Confirm final width, height, units, orientation, margins and any required logos. Distinguish physical trim size from a screen resolution.
3. Prefer Typst unless the venue requires another format. Mark assumed settings provisional. Ask before changing the research question or using paid resources.

**Output.** `D/plan.md` with brief, sources and constraints.

**Advance when** the canvas has explicit units and the brief identifies print or screen and the source files open.

## 2. Evidence

**Inputs.** Brief, derivations, experiment records and any existing ledger.

**Do.**

1. Create `D/claims.csv` from the [template](../templates/claim-ledger.csv) or a copy of the relevant rows. Preserve existing IDs and leave the original intact.
2. Open each source. Check assumptions, denominators, work budgets and uncertainty. Separate proved bounds from observed rates. Omit unsupported findings and record gaps.
3. Map each panel in the plan to a message, claim IDs and a proof step or figure. Record the generating command for each data plot.

**Output.** Local ledger and evidence map in `D/plan.md`.

**Advance when** `claims check D/claims.csv` exits 0 and every planned finding has supported evidence.

## 3. Compose

**Inputs.** Evidence map and venue constraints.

**Do.**

1. Sketch the reading path from question to central result to limitations. Make the title and strongest visual understandable without a presenter.
2. Set the actual page dimensions. Reserve the venue's safe margins. Align related panels and place labels beside curves. State units and the baseline in the caption.
3. Include a short derivation or methods panel for close reading. Define tensor dimensions and the transform before using them. Keep acknowledgments and required disclosures legible.
4. Write a short walk-through in the plan for a visitor who asks how the result was obtained.
5. Put `// claim: C1` with the appropriate ID beside each finding, including captions and notes. For formats without comments use a companion Markdown transcript with the same markers and check that file.

**Output.** `D/main.typ` or venue source, updated plan and any transcript.

**Advance when** the main result and its scope appear on the poster and the evidence map covers all findings.

## 4. Review

**Inputs.** Source, plan and local ledger.

**Do.**

1. Run `typst compile D/main.typ D/main.pdf` or the equivalent build. Run `pdfinfo D/main.pdf` and `pdftoppm -scale-to 1600 -png D/main.pdf D/review`.
2. Check for one page. Convert PDF points to inches by dividing by 72 and compare both axes to the requested trim size. Inspect the thumbnail for reading order and full-size crops for clipping and raster blur. Flag any untested physical proof.
3. Compare visible values and qualifications against the evidence. Run `claims check D/claims.csv --doc D/main.typ --strict`, substituting the transcript if needed. Include additional annotated files with repeated `--doc`.
4. Log defects, fixes and untested conditions. Rebuild and repeat affected checks after edits.

**Output.** PDF and `D/review.md` with commands, results and remaining limitations.

**Advance when** the build and strict check pass, dimensions match, and every rendered page has been inspected. Report blocked checks explicitly.

## 5. Checkpoint

**Inputs.** Project changes and review record.

**Do.**

1. Follow [repository checkpoint](repository-checkpoint.md) through inspection and verification. Separate editable sources from generated previews.
2. Return the source, PDF and review status. Leave deletion, commits, pushes and submission to explicit user authorization.

**Output.** Read-only checkpoint report in the response.

**Advance when** every changed path is classified and the report names any pending checks.

Inspired by [johanvx/agentic's scientific poster guidance](https://github.com/johanvx/agentic/tree/main/skills/scientific-poster). Written independently for this playbook.
