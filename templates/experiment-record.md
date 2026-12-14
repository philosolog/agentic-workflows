# Experiment record

Copy this file to `EXP/record.md` in the target project and fill it in stage by stage. Write `Assumed: ...` for a default you chose, and `n/a` with a reason for a field that does not apply. Keep commands exact so another person can rerun them from the project root.

## Intake

- Question:
- Methods and baseline:
- Metric (and which direction is better):
- Dataset and preprocessing (source, version):
- Seeds, budget, and stopping rule:
- Assumptions and answered questions:

## Plan

- Revision and environment:
  - Commit (`git rev-parse HEAD`):
  - Tracked files modified? (`git status --porcelain`; diff saved to):
  - Interpreter and key packages (`trials env ... --out EXP/environment.json`):
  - Hardware, if it affects the metric:
- Input checksums:
- Commands:
  - Trial command template:
  - Plan: `EXP/plan.json` (N trials). Smoke plan: `EXP/smoke/plan.json`
- Seeds:
- Expected outputs (metrics every ok trial reports, files it writes):
- What counts as a failed run:

## Smoke test

- Command:
- What was checked (dimensions, finite values, representative output, invariant):
- Result (`trials check EXP/smoke/plan.json --complete`):

## Run

- Run and resume command:
- Run counts and exclusions (ok / failed / excluded, with causes):
- Completeness check (`trials check EXP/plan.json --complete`):

## Results

- Metrics and variability (summary table or link to `EXP/summary.md`):
- Raw results and plot paths:
  - Per-run records: `EXP/runs/`
  - Flat table: `EXP/results.csv`
  - Plotting command:
  - Figure:

## Interpretation and open questions

- What the result supports:
- What remains uncertain:

## Corrections

One entry per error found after an output was produced. Write `none` if there were none.

- Error:
  - Cause:
  - Affected outputs:
  - Recomputed? (command and date):

## Checkpoint

- Checks run and results:
- Files ready to commit:
- Commit or push (only with explicit approval):
