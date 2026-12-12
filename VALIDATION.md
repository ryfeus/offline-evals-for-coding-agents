# Public export validation

> This record covers the previous export. For the current selection across Harbor and MLflow,
> including the native reviews, see the [demo guide](DEMO.md).

On October 25, 2026, a clean copy of the public files was tested independently of the private
workspace, original virtual environment, agent settings, and local MLflow database. The check used
Python 3.14.6, Harbor 0.24.0, Docker 28.5.1, and MLflow 3.17.1. Dependencies were installed with
`uv sync --locked --extra tracking`.

| Check | Result |
|---|---|
| Ruff | PASS |
| Unit / regression tests | 73 passed |
| Public artifact audit | 972 files, 10 jobs, 23 trials. All hashes matched |
| Oracle controls | 3/3 PASS |
| Nop controls | 0/3. Smoke checks passed and the target criteria failed |
| Hardcoded control | Passed on primary data and failed on alternate data |
| Luna BEFORE → AFTER | Reward fell from 1 to 0. Both runs returned 160 / 170 USD |
| Original solution after regrading | All files matched the source |
| Fresh MLflow import | 23 runs, 23 traces, 12 runs with the series tag |
| Repeat MLflow import | IDs were stable and the archived evidence was preserved |
| Regrade linkage | The source was found. The trace included only the root and verifier spans |
| Harbor smoke test | The UI loaded, all 23 trial detail endpoints responded, and dialogues and artifacts were accessible |
| MLflow smoke test | The UI and HTTP API returned all 23 runs |
| Live configuration resolution | All eight YAML configurations resolved with `--print-config` |
| Relative links in documentation | All targets existed |

The checks required no new paid model calls. Access to models in other AWS accounts was outside the
scope of validation. The unit suite passed with one SQLAlchemy loader deprecation warning from
MLflow. The UI smoke test checked HTTP responses only.

Docker could not bind-mount the system temporary directory on the first attempt. The full check
passed in a clean copy under the clone directory using the existing benchmark and Docker settings.

The export anonymized personal paths and account metadata and excluded credentials, agent settings,
caches, nested Git repositories, and symlinks. An additional scan of the selected evidence found no
credential patterns or personal identifiers. The archive records historical task and source hashes
separately from public export hashes.

At the end of the migration, the source repository, destination HEAD, and destination remote were
intact. The staged diff was empty. The migration was left in the destination working tree without a
commit or push.

To reproduce the checks, see the [README](README.md), [regrade walkthrough](DEMO.md), and
[manifest](runs/public-manifest.json).
