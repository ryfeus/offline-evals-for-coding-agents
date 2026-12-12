# Three Harbor tasks

This directory contains one local dataset named `benchmark`. Each task runs independently.

- Add a daily breakdown of net sales in [daily-breakdown](daily-breakdown/instruction.md).
- Account for a partial refund in [partial-refund](partial-refund/instruction.md).
- Find and fix a pagination bug and explain the cause in [missing-refunds](missing-refunds/instruction.md).

Each task includes `instruction.md`, `task.toml`, `environment/`, `tests/`, and `solution/`.
The application, services, and verifier are duplicated so you can read, edit, and run any
task on its own. The order and refund fixtures are in `environment/orders/fixtures.json`
and `environment/refunds/fixtures.json`. The verifier reads expected results from `tests/cases.json`.

The main container exposes the `inspect-report-services` and `validate-sales-report` skills
from `environment/skills/` at `/skills`. Claude Code and Codex can discover them through
`skills_dir` and the project skill paths, including in interactive mode.

The shared `benchmark/persona.md` defines the customer's role and selects an opening request
and follow-ups for the current task. Each trial starts a new conversation. The four job
configurations in `configs/interactive/<agent>.yaml` specify the user model, CLI version,
ACP bridge, limits, and persona path. Each `task.toml` uses Harbor's native `[agent]`,
`[verifier]`, `[environment]`, and `[[artifacts]]` sections.

Run these commands from the repository root with Docker running.

```sh
# Run all three tasks in one job on one dataset
uvx harbor==0.24.0 run -p benchmark -a oracle -e docker -n 1 -r 0 \
  -o "$PWD/runs"
uvx harbor==0.24.0 run -p benchmark -a nop -e docker -n 1 -r 0 \
  -o "$PWD/runs"

# Run one task while keeping its dataset name in Harbor
uvx harbor==0.24.0 run -p benchmark -i missing-refunds -a oracle -e docker -n 1 -r 0 \
  -o "$PWD/runs"
```

For interactive runs, start Docker, run `scripts/check.py` successfully, and export your
AWS credentials. Run these commands from the repository root.

```sh
# Run three trials with Luna 6 as the coding agent and Sonnet 5.5 as the synthetic user
uvx harbor==0.24.0 run -p benchmark -c configs/interactive/luna.yaml

# Run one trial with the same configuration
uvx harbor==0.24.0 run -p benchmark -i daily-breakdown -c configs/interactive/luna.yaml

# Use the optional runner to check the gate, export credentials, and collect artifacts
uv run python scripts/run_interactive.py all --agent luna --skip-judge
uv run python scripts/run_interactive.py partial-refund --agent luna --skip-judge
```

`all` runs one job with sequential trials in independent environments. All four interactive
configurations use the shared persona and Sonnet 5.5 as the synthetic user. In `luna.yaml`,
Luna 6 is the coding agent. Pass `--skip-judge` to the runner to disable the optional Sonnet
explanation judge. Direct Harbor commands skip this judge.

See the [full gate, Bedrock configurations, and results viewer](../README.md).
