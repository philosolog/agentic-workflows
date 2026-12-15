# Scientific writing

Edit technical prose while preserving mathematical meaning, qualifications and citations. For a new evidence-backed document use [research write-up](research-writeup.md).

| Term | Meaning |
| --- | --- |
| Project | Current target repository or working directory |
| Outputs | Response by default, project files only when requested |

## 1. Scope

**Inputs.** Requested passage, surrounding definitions and audience.

**Do.**

1. Identify the intended decision, genre, word limit and allowed edit depth. Respect course or venue rules.
2. List invariants including quantifiers, norm, units, uncertainty, citation keys, labels and macros.

**Output.** Editing brief and invariant list in the response.

**Advance when** the editable span and protected meaning are explicit.

## 2. Revise

**Inputs.** Brief and original passage.

**Do.**

1. Lead with the question or result. Give each paragraph one job. Name the actor, comparison baseline and conditions. Define symbols before use.
2. Preserve distinctions such as expected versus almost sure convergence and upper bound versus equality. Flag unsupported changes separately. Keep edits local.

**Output.** Revised passage or requested source patch.

**Advance when** each factual sentence maps to the original or checked evidence.

## 3. Proofread

**Inputs.** Original, revision and build instructions.

**Do.**

1. Compare equations, indices, negations, references and assumptions side by side. Check that captions stand alone and conclusions retain caveats.
2. For source edits compile the parent document, inspect changed pages and rerun any existing claim checks. For prose alone compare word counts and read in context.

**Output.** Revision and concise verification report.

**Advance when** meaning is preserved and unverified items or blocked builds are disclosed.

Original workflow inspired by [johanvx/agentic](https://github.com/johanvx/agentic/tree/main/skills/scientific-writing).
