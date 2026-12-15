# Paper

Resume a research manuscript from its first unresolved question through evidence review and a submission audit. For a single finished note use [research write-up](research-writeup.md). Use the existing manuscript directory or `writeup/<slug>/`.

| Term | Meaning |
| --- | --- |
| Project | Current target repository or working directory |
| Outputs | Paths relative to the manuscript directory unless specified |

## 1. Locate

**Inputs.** Project instructions, manuscript and records.

**Do.**

1. Inventory drafts, referee reports, proofs and runs. Read venue and AI rules. Mark each stage complete, partial or blocked with paths.
2. Identify the earliest gap affecting the requested deliverable. Skip completed stages only after checking their artifacts.

**Output.** state.md with question, target venue and next decision.

**Advance when** each completed stage has a usable artifact.

## 2. Position

**Inputs.** Question and accessible prior work.

**Do.**

1. Build related.md with one row per source giving precise page or theorem, assumptions, metric, result and relevance. Mark inaccessible sources unverified.
2. Compare like assumptions. Distinguish an extension from a reproduction. Replace unsupported priority claims with a narrow question.

**Output.** related.md and a proposed contribution in state.md.

**Advance when** every external comparison has a locator or is withheld.

## 3. Establish evidence

**Inputs.** Contribution and source records.

**Do.**

1. Trace each theorem to hypotheses and proof steps. Check dimensions, limiting cases and whether expectations are conditional. Record gaps.
2. For empirical claims trace seeds, budgets, failures and error bars. Route missing runs to [numerical experiment](numerical-experiment.md) within approved resources.

**Output.** evidence.md mapping candidate claims to files and unresolved gaps.

**Advance when** each intended claim has checked evidence or is explicitly excluded.

## 4. Draft

**Inputs.** Evidence map and venue limits.

**Do.**

1. Outline the argument for an advisor. Put dependencies before results. Resolve any change of research question with the user.
2. Use [research write-up](research-writeup.md) stages 1–5 for the ledger, source and rendered draft. Write the abstract after results and limitations.

**Output.** claims.csv, manuscript source, PDF and corrections log.

**Advance when** strict ledger check passes and the abstract matches the results.

## 5. Audit

**Inputs.** Rendered draft, venue rules and reviewer comments.

**Do.**

1. Check anonymization, bibliography, figure provenance, length and reproducibility. Map reviewer requests to changes and page numbers.
2. Rebuild after edits. Update state.md with unresolved risks and the next action. Finish with [repository checkpoint](repository-checkpoint.md) in read-only mode.

**Output.** state.md and review report.

**Advance when** each requirement is verified or flagged and no submission has occurred.

Original workflow inspired by [johanvx/agentic](https://github.com/johanvx/agentic/tree/main/skills/paper).
