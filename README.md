# Agentic Workflows

Private playbook for recurring software and numerical research tasks. Open the target project first, read its `AGENTS.md`, then point your agent to the workflow you want it to use.

| Workflow | Use when |
| --- | --- |
| [Repository checkpoint](workflows/repository-checkpoint.md) | Review pending changes, run relevant checks, or publish a verified checkpoint. |
| [Numerical experiment](workflows/numerical-experiment.md) | Reproduce a result or compare numerical methods under a shared protocol. |
| [Experiment record](templates/experiment-record.md) | Record enough detail to rerun an experiment and interpret its outcome. |

Example prompt: “Use the numerical experiment workflow to compare these two samplers. Work in the current project and record the exact run commands.”

Keep this repository focused on reusable instructions and templates. Store project-specific results in the project that produced them. Review new files for credentials, private data, and transcripts before committing.
