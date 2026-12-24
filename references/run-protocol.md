# Run protocol

This is the file format and resume contract behind stages 2 to 5 of the [numerical experiment](../workflows/numerical-experiment.md) workflow. `scripts/trials.py` implements it with the Python standard library, but any agent or script that follows these rules produces compatible records.

## Plan file

`EXP/plan.json` is a JSON object:

```json
{
  "name": "antithetic-vs-plain",
  "command": ["python3", "exp.py", "--method", "{method}", "--n", "{n}", "--seed", "{seed}"],
  "expected_metrics": ["abs_error"],
  "timeout_s": 600,
  "trials": [
    {"trial_id": "method-plain_n-1000_s0", "seed": 0, "params": {"method": "plain", "n": 1000}}
  ]
}
```

- `command` is an argv list. It runs without a shell, from the directory where `trials.py run` starts (the project root, or `--cwd`). Placeholders are `{trial_id}`, `{seed}`, and each key in `params`. Lists and objects in `params` are substituted as JSON.
- `trial_id` matches `[A-Za-z0-9][A-Za-z0-9._-]*` and is unique. `seed` is an integer. `params` may not use the names `trial_id` or `seed`.
- `expected_metrics` and `timeout_s` are optional. Other top-level keys, such as `revision` or `notes`, are allowed and ignored by the script.

## What a trial command must do

- Print a JSON object of numeric metrics as its last non-empty stdout line, for example `{"abs_error": 0.0012}`.
- Exit nonzero when a project-specific invariant fails.
- Write any extra files to the directory in `AW_ARTIFACT_DIR`, and overwrite them on rerun.

The runner also sets `AW_TRIAL_ID`, `AW_SEED`, `AW_PARAMS_JSON`, and `AW_RUNS_DIR`.

## Per-run record

Each attempted trial leaves `runs/<trial_id>.json`, `runs/<trial_id>.log` (the expanded command, stdout, and stderr), and `runs/<trial_id>.artifacts/`. The record holds:

| Field | Meaning |
| --- | --- |
| `trial_id`, `seed`, `params`, `command` | What ran, with placeholders expanded |
| `fingerprint` | SHA-256 of the trial id, seed, params, expanded command, and expected metrics |
| `status` | `ok` or `failed` |
| `error` | Why the trial failed, or `null` |
| `metrics` | The parsed metrics object |
| `returncode`, `started_at`, `finished_at`, `duration_s` | Process outcome and UTC timing |
| `revision` | `commit` and `dirty_tracked_files` of the working directory, or `null` outside Git |
| `log` | Log file name, relative to the runs directory |

A trial is `failed` when the command exits nonzero, cannot start, times out, prints no JSON object on its last stdout line, reports a non-numeric or non-finite metric, or omits an expected metric.

Records are written to a temporary file, flushed, and renamed into place, so a record is either complete or absent.

## Trial states and resume rules

| State | Meaning | `trials.py run` |
| --- | --- | --- |
| `pending` | No record | Runs it |
| `ok` | Record with `status: ok` and the current fingerprint | Skips it; never rewrites its files |
| `failed` | Record with `status: failed` and the current fingerprint | Skips it unless `--retry-failed` |
| `stale` | Record whose fingerprint no longer matches the plan | Refuses to start |
| `corrupt` | Record that is unreadable or names another trial | Refuses to start |

Resuming is rerunning the same command. An interrupted trial has no record, so it is pending. On a case-insensitive disk (the default on Windows and macOS), `run` also refuses a plan with trial ids that differ only in case, because they would share one record file. Only one runner may use a runs directory at a time: `run` holds `runs/.lock` while it works. If a runner was killed and the lock remains, delete the lock file after confirming no runner is active.

Records in the runs directory that the plan does not list are reported as orphans by `status` and `check`.

## Commands

All commands take the plan path and an optional `--runs DIR` (default: `runs/` beside the plan).

| Command | Purpose |
| --- | --- |
| `trials.py grid --name N --command JSON --param k=v1,v2 --seeds 0:5 --expect M [--timeout S] --out PLAN` | Write a plan from a grid. `--seeds` takes `start:stop` (stop excluded) or a comma list. `--expect` takes a comma list or repeats |
| `trials.py run PLAN [--dry-run] [--max-trials K] [--only ID ...] [--retry-failed] [--cwd DIR]` | Run pending trials. Exits 1 if a trial failed in this invocation, 2 if it refused to start |
| `trials.py status PLAN [--json] [--all]` | Count trials in each state; lists the first 10 ids per state unless `--all` |
| `trials.py check PLAN [--complete]` | Exit 0 when records are consistent with the plan; with `--complete`, also require every trial to be `ok` |
| `trials.py summary PLAN [--metric M] [--group-by P] [--format md\|csv\|json] [--out FILE]` | Per-group n, mean, sample sd, sem, min, median, and max of `ok` trials. Groups default to the parameters that vary |
| `trials.py export PLAN [--out FILE]` | One CSV row per planned trial, for plotting |
| `trials.py env [--package P,...] [--tool T,...] [--cwd DIR] [--out FILE]` | JSON snapshot of the interpreter, platform, named package and tool versions, thread-count variables, lockfile hashes, and revision. Run it under the same interpreter as the trials; see [Python environments](python-environments.md) |
