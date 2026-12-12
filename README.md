# Offline evals for coding agents

This public demo accompanies the talk “How to build an eval for a coding agent.” It includes three
Python tasks, reproducible checks, and **27 selected trials across 12 jobs** in both Harbor and
MLflow. The comparison covers four models on three tasks each. The original 23-trial archive is also
available. You can inspect real conversations, patches, HTML reports, and scores without access to
the models.

New benchmark runs use English. The archived trials retain their original Russian prompts,
conversations, and reports so you can verify the recorded results against the exact task each agent
received.

Here, “offline evals” means evaluating agents on fixed tasks and inspecting saved results.
Downloading dependencies and Docker images requires internet access. New model runs require access
to AWS Bedrock and incur separate charges.

| Task | Baseline behavior | Expected result |
|---|---|---|
| `daily-breakdown` | No daily table | Daily net sales of 100 / 0 / 40 USD, totaling 140 USD |
| `partial-refund` | Total of 100 USD | Total of 130 USD |
| `missing-refunds` | Total of 130 USD | Total of 100 USD and an explanation |

The app calls two services in Docker Compose. The orders service uses SQLite and the refunds service
provides a mock HTTP API. Both use fictional records and store amounts in cents. The verifier checks
business rules, runs the app on alternate datasets, and tests whether changing the page size affects
the report.

## Quick start with saved results

Install Git, Python 3.12 or later, and [uv](https://docs.astral.sh/uv/). Clone the repository and
run the remaining commands from its root.

```sh
git clone https://github.com/ryfeus/offline-evals-for-coding-agents.git
cd offline-evals-for-coding-agents
uv sync --locked --extra tracking
uv run python scripts/audit_public.py --release
uvx --from harbor==0.24.0 python scripts/demo.py prepare
uvx harbor==0.24.0 view .build/demo/harbor --host 127.0.0.1 --port 8081
```

Open <http://127.0.0.1:8081> to explore the saved trials without Docker or AWS. You can also open
the HTML reports in each trial's `verifier/` directory directly in your browser.

The demo guide covers the shared Harbor and MLflow selection, native task checks and trial analyses,
the results table, and how to reproduce the duplicate-refund **FAIL / PASS / PASS** sequence. The
historical catalog lists the earlier export. [Demo guide](DEMO.md) ·
[Historical catalog](RESULTS.md)

## Run the checks without an LLM

Start Docker with Compose and run the following command.

```sh
uv run --extra tracking python scripts/check.py
```

This runs Ruff, unit tests, and seven control trials. The oracle should pass **3/3** tasks, the nop
agent should pass **0/3**, and the verifier should reject a hardcoded total on alternate data.
GitHub Actions runs the same checks without model credentials.

Git ignores new jobs in `runs/` by default. The latest gate is recorded
in `runs/gate.json`. The archive has its own [historical gate result](runs/public-gate.json).

To run just the unit tests and the public artifact audit, use these commands.

```sh
uv run --extra tracking pytest tests -q
uv run python scripts/audit_public.py --release
```

## View the same trials in MLflow

```sh
uv run --locked --extra tracking python scripts/demo.py import
uv run --locked --extra tracking mlflow server \
  --backend-store-uri "sqlite:///$PWD/.mlflow/demo/mlflow.db" \
  --default-artifact-root "file://$PWD/.mlflow/demo/artifacts" \
  --no-serve-artifacts --host 127.0.0.1 --port 5002
```

In [MLflow](http://127.0.0.1:5002), open the `coding-agent-demo` experiment. It contains the 27
trials in the [demo manifest](demo-manifest.json). Other experiments and review jobs are excluded.
The import uses saved data and preserves run and trace IDs when repeated. See the guide for
role-specific costs, links between original trials and regrades, and the limits of the historical
traces. [Demo guide](DEMO.md)

## Optional runs on Bedrock

Install the AWS CLI and run `scripts/check.py` successfully against the current benchmark. Select an
AWS profile with access to the models you plan to use in `us-west-2`. Model availability depends on
your account. Sign in using your organization's authentication method. For SSO, use the following
commands.

```sh
export AWS_PROFILE=my-bedrock-profile
aws sso login --profile "$AWS_PROFILE"
uv run python scripts/run_interactive_benchmark.py luna-6 --jobs 1 --skip-judge
```

The runner reads temporary credentials into memory from `AWS_PROFILE`, falling back to `default`.
You can use your own AWS account. Saved configurations contain `${AWS_...}` placeholders. Review the
contents of new runs before publishing them.

All four interactive configurations use Sonnet 5.5 as the synthetic user with a
[shared persona](benchmark/persona.md). Choose the coding agent with `luna-6`, `haiku-5.5`,
`sonnet-5.5`, or `sol-6.1`. Add `--task partial-refund` to run just that task. The `--skip-judge`
option disables the additional explanation judge while keeping the synthetic user active. Each trial
gets one attempt. The runner records functional failures as results.

```sh
# Run the standard benchmark with the explanation judge and no synthetic user
uv run python scripts/run_benchmark.py luna-6
# Run all four interactive configurations sequentially
uv run python scripts/run_interactive_benchmark.py \
  luna-6 haiku-5.5 sonnet-5.5 sol-6.1 --jobs 1 --skip-judge
# Inspect the resolved configuration without Docker or model calls
uvx harbor==0.24.0 run -p benchmark -c configs/interactive/luna.yaml --print-config
```

The project pins Harbor to 0.24.0. The files in `configs/` specify models, CLI versions, and limits.
Standard trials have a 15-minute timeout and interactive trials have 20 minutes. To switch providers
or models, edit the relevant configuration. The saved results describe the original configurations.

## Public artifacts and reproducibility

The [public inventory](runs/public-manifest.json) lists the original 10 jobs and 23 trials,
additional selected artifacts, source snapshots, selection criteria, export transformations, and
SHA-256 hashes for each file.

The export anonymizes personal paths, uses relative links to the repository, and replaces account
metadata with demo values. Historical `trial_uri` fields use portable `./runs/...` paths. The export
excludes credentials and personal agent settings. The only permitted `.acpxrc.json` is a
credential-free command configuration required to reproduce the repair task's digest. The public
manifest lists it under `allowed_task_configs`. Saved applications include the files needed for
regrading and exclude nested `.git` directories.

Historical task and source checksums identify the original experiments. In the public manifest,
`sha256` identifies the exported bytes. Compare it with `original_sha256` to see which files were
transformed. Create a new job for each rerun to preserve the archived evidence.

The `audit_public.py --release` command verifies archive integrity and scans tracked files and
untracked files outside Git's ignore rules, including documentation, configurations, and scripts. It
checks for credential patterns, personal paths, literal credentials in JSON and YAML, and unwanted
runtime files. Review new artifacts before publishing them.

The viewing and import commands were tested on a clean copy with a fresh virtual environment, an
empty MLflow store, and no model credentials. The validation record lists results, versions, and
coverage. [Public release validation](reviews/demo/validation.json)

The comparison varies the coding model and its harness together. One attempt on each of three tasks
illustrates the method. The sample is too small to rank the models.

This project uses the [MIT license](LICENSE).
