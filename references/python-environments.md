# Python environments for reproducible runs

The [numerical experiment](../workflows/numerical-experiment.md) workflow uses this reference in stage 2, when it records the environment, and whenever a trial script needs packages the project does not already declare.

## Keep the project's toolchain

Use whatever the project already uses: its `pyproject.toml` and lockfile, `requirements.txt`, conda environment, or plain system Python. Do not migrate a project to another tool as part of an experiment. If the project has no environment yet and needs third-party packages, ask the user before creating one.

When `uv` is installed and the user is happy to use it, it is a convenient default for new work:

| Situation | Command |
| --- | --- |
| A uv project (`uv.lock` present) | `uv run python exp.py ...` runs against the locked environment. |
| A standalone trial script with a few dependencies | Declare them inline (PEP 723) with `uv add --script exp.py numpy`, then run `uv run --no-project exp.py ...`. The script carries its own dependency list. |
| A one-off command-line tool | `uvx ruff check .` |

Check for `uv` with `command -v uv` before using it. If it is missing, use the project's existing tools or ask; do not install it without the user's approval.

## Record the environment

Record the environment from the same interpreter that runs the trials. The `env` subcommand of the helper writes a JSON snapshot: Python version, platform, the versions of the packages you name, the versions of tools you name, thread-count variables, lockfile hashes, and the code revision.

```sh
trials env --package numpy,scipy --tool uv,typst --out EXP/environment.json
# when trials run under uv:
uv run python <agentic-workflows>/scripts/trials.py env --package numpy,scipy --out EXP/environment.json
```

A package reported as `null` is not installed for that interpreter, which usually means the snapshot ran under a different interpreter from the trials.

## Sources of run-to-run variation

Seeds fix the random streams your code draws from. They do not fix everything:

- **Thread counts.** Parallel BLAS and OpenMP reductions can sum in a different order from run to run, which changes the last few digits of floating-point results. When results must match bit for bit, set `OMP_NUM_THREADS=1` (and `MKL_NUM_THREADS` or `OPENBLAS_NUM_THREADS` for the BLAS in use) in the trial command's environment, and record it.
- **Library versions.** A new NumPy or SciPy can change default algorithms or random streams. The snapshot records versions so a later difference can be traced.
- **Hash seeds.** Iterating over a Python `set` or a `dict` built from one can change order between runs unless `PYTHONHASHSEED` is fixed.
- **Hardware.** GPU kernels and some CPU vector instructions are not deterministic by default. Record the hardware when the metric depends on it, and say in the record whether results are expected to match exactly or only within a tolerance.

The idea of preferring uv for new Python work without migrating existing projects was prompted by the uv guidance in [johanvx/agentic](https://github.com/johanvx/agentic); the text is original to this repository.
