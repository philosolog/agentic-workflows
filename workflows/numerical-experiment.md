# Numerical experiment

Use this workflow to reproduce a result or compare numerical methods under a shared protocol. It runs in the target project, and every output stays there. `<agentic-workflows>` below means the path to this repository's checkout.

The workflow has six stages. Each stage lists the inputs it needs, the output it leaves, and the check that lets the workflow advance. Do not start a stage until the previous stage's check passes. When a later stage shows that an earlier decision was wrong, go back to that stage, update its output, and say so in the record.

Conventions used below:

- `EXP` is the experiment directory, `experiments/<YYYY-MM-DD>-<slug>/` in the target project, unless the project already has a convention for experiment outputs. Follow the project's convention when it has one.
- `trials` means `python3 <agentic-workflows>/scripts/trials.py`, run from the target project's root. It needs only the Python standard library. The plan format, per-run record format, and resume rules are in [the run protocol](../references/run-protocol.md).
- The record is `EXP/record.md`, copied from [the experiment record template](../templates/experiment-record.md). Fill it in as you go, not at the end.

## 1. Intake

**Inputs.** The user's request. The target project's `AGENTS.md`, `CLAUDE.md`, README, and any contributing or experiment notes. The code and data the experiment will use.

**Do.**

1. Read the project's instructions and follow them where they differ from this guide.
2. State the question, the baseline, and the metric, including which direction is better. Identify the data and its version. Define the stopping rule and run budget (trials, seeds, wall-clock or compute limits) before comparing results. A fixed number of seeds per arm is the default stopping rule.
3. Fill gaps with a reasonable default and record it as `Assumed: ...`. Ask the user only when a missing decision materially changes the experiment, for example which metric decides the comparison, which baseline counts, access to private data, or a budget well beyond what the request implies.
4. Choose `EXP` and copy the record template there.

**Output.** `EXP/record.md` with the Intake section filled.

**Advance when** every Intake field has a value or an explicit `Assumed:` line, and no open question would change the plan.

## 2. Plan

**Inputs.** The Intake section. The code at the revision you will run.

**Do.**

1. Record the code revision (`git rev-parse HEAD`) and whether tracked files are modified (`git status --porcelain`). Prefer a clean revision. If you must run with local changes, save the diff (`git diff > EXP/code.diff`).
2. Record the environment with `trials env --package <key packages> --out EXP/environment.json`, run under the same interpreter as the trials. Add the hardware when it affects the metric. [Python environments for reproducible runs](../references/python-environments.md) covers toolchains, `uv`, and sources of run-to-run variation such as thread counts.
3. Record the input data version and preprocessing: paths, versions, and checksums (`sha256sum <file>`) for files that could change.
4. Write the trial command as an argv template with `{seed}`, `{trial_id}`, and parameter placeholders. The command must print a JSON object of metrics as its last stdout line. Wrap the project's code in a small script if it does not do that already. Use matching inputs and budgets for paired comparisons: every arm gets the same seeds and sizes.
5. List the expected outputs: the metric names every successful trial must report, and any files a trial writes.
6. Define a failed run. By default a trial fails when it exits nonzero, times out, omits an expected metric, or reports a non-finite metric. Add project-specific invariants, for example a residual tolerance or a conserved quantity, and make the trial command exit nonzero when they fail.
7. Write `EXP/plan.json` and a small `EXP/smoke/plan.json` that uses the same command with tiny sizes and one seed per arm. `trials grid` writes either from a parameter grid:

   ```sh
   trials grid --name <slug> --command '["python3", "exp.py", "--method", "{method}", "--seed", "{seed}"]' \
     --param method=baseline,candidate --seeds 0:10 --expect <metric> --timeout 600 --out EXP/plan.json
   ```

**Output.** `EXP/plan.json`, `EXP/smoke/plan.json`, `EXP/environment.json`, and the Plan section of the record.

**Advance when** `trials run EXP/plan.json --dry-run` prints every trial with a fully expanded command, `trials status EXP/plan.json` shows every trial pending, and the record names the revision, environment, inputs, command, seeds, expected outputs, and failure definition.

## 3. Smoke test

**Inputs.** `EXP/smoke/plan.json`.

**Do.**

1. Run `trials run EXP/smoke/plan.json`. Records go to `EXP/smoke/runs/`.
2. Open one record and one log. Check dimensions, finite values, and a representative output. Check one invariant with a known answer when the problem has one, such as an analytic value, a tolerance, or error falling as the size grows.
3. Fix problems and rerun. If you change code, return to stage 2 and update the revision and plan. Smoke results never count toward the comparison.

**Output.** `EXP/smoke/runs/` and the Smoke test section of the record, with the commands run and what you checked.

**Advance when** `trials check EXP/smoke/plan.json --complete` exits 0 and the invariant checks you listed pass.

## 4. Run and resume

**Inputs.** `EXP/plan.json` at the recorded revision.

**Do.**

1. Run `trials run EXP/plan.json`. Each trial writes `EXP/runs/<trial_id>.json` atomically, plus a log and an artifact directory. These per-run records are the raw results; keep them.
2. To resume after an interruption, run the same command again. Trials with an `ok` record are skipped and their files are not touched. Pending trials run. Failed trials rerun only with `--retry-failed`, after you understand the cause. A trial interrupted mid-run has no record and counts as pending.
3. If `trials run` refuses because records are stale (the plan changed after they were written) or corrupt, stop. Restore the plan, or ask the user before moving those records aside. Never delete completed records to make a run go through.
4. Record every failure and its cause in the record. When you find that an earlier output was wrong, add it to the record's Corrections section. Say what was wrong and why, list the files that relied on it, and mark each one as regenerated or still outdated. Respect the stopping rule: do not add seeds or trials after seeing results unless the rule set in stage 1 says so.

**Output.** `EXP/runs/` with one record and one log per attempted trial.

**Advance when** `trials check EXP/plan.json --complete` exits 0, or when every remaining failure is explained in the record as an exclusion under the failure definition and `trials check EXP/plan.json` (without `--complete`) exits 0.

## 5. Review

**Inputs.** `EXP/runs/` and the record.

**Do.**

1. Write the summary and the flat table:

   ```sh
   trials summary EXP/plan.json --out EXP/summary.md
   trials export EXP/plan.json --out EXP/results.csv
   ```

2. Make the figure from `EXP/results.csv` with a script in the project, and record the exact plotting command.
3. Report the number of runs per arm (completed, failed, excluded), the summary statistic, and its variability (sd and sem by default, or a confidence interval if the project prefers). Report paired differences when arms share seeds.
4. Link the raw records and the plotting command from the record. State what remains uncertain: few seeds, sensitivity to settings you did not vary, regimes you did not test, and any assumption from stage 1 that the result depends on.

**Output.** `EXP/summary.md`, `EXP/results.csv`, the figure, and the Results and Interpretation sections of the record.

**Advance when** every number in the record traces to a command in the record and a file in `EXP/runs/`, and the record lists the open questions. To turn the results into a note, report, or paper, continue with the [research write-up](research-writeup.md) workflow.

## 6. Checkpoint

**Inputs.** The target project's working tree.

**Do.** Follow the [repository checkpoint](repository-checkpoint.md) workflow in the target project: report the changes, run the project's relevant checks, and decide with the project's conventions which experiment files belong in version control. The record, plans, summary, and small CSV files usually do. Large raw outputs may not.

**Output.** A checkpoint report that lists the files ready to commit, the checks run, and any checks not run.

**Advance when** the user explicitly approves a commit or push. Without that approval, stop here and leave the files uncommitted.
