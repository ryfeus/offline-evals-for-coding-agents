# Four coding agents with Sonnet as the shared user

On October 25, 2026, **all 12 trials passed** in series `sonnet-user-20261025T143322Z`. Each agent
had one attempt per task. No infrastructure exceptions occurred. Harbor 0.24.0 ran Luna 6 and Sol
6.1 through Codex 0.162.1 and Haiku 5.5 and Sonnet 5.5 through Claude Code 2.1.296. All trials used
the same Sonnet 5.5 synthetic user with a shared persona, medium reasoning, 60 turns, a $5 budget,
and a 1,200-second timeout. The judge was disabled.

| Coding agent | Task / trial | Reward | Tool calls | Execution (s) | Verifier (s) | User cost (USD) |
|---|---|---:|---:|---:|---:|---:|
| Luna 6 | [daily-breakdown](runs/interactive-20261025T143326Z-luna-6/daily-breakdown__hPGjHBG) | 1 | 17 | 75.29 | 10.55 | 0.0543289 |
| Luna 6 | [missing-refunds](runs/interactive-20261025T143326Z-luna-6/missing-refunds__JeERu2d) | 1 | 19 | 85.00 | 1.48 | 0.0316273 |
| Luna 6 | [partial-refund](runs/interactive-20261025T143326Z-luna-6/partial-refund__Ux8h6kB) | 1 | 12 | 73.05 | 1.66 | 0.0283319 |
| Haiku 5.5 | [daily-breakdown](runs/interactive-20261025T144215Z-haiku-5.5/daily-breakdown__xEAHD7f) | 1 | 24 | 69.18 | 10.15 | 0.0274383 |
| Haiku 5.5 | [missing-refunds](runs/interactive-20261025T144215Z-haiku-5.5/missing-refunds__srdm7Nb) | 1 | 23 | 48.95 | 1.43 | 0.0236851 |
| Haiku 5.5 | [partial-refund](runs/interactive-20261025T144215Z-haiku-5.5/partial-refund__Xkw4Jtd) | 1 | 19 | 47.11 | 1.36 | 0.0277574 |
| Sonnet 5.5 | [daily-breakdown](runs/interactive-20261025T144215Z-sonnet-5.5/daily-breakdown__YT5afN2) | 1 | 20 | 79.90 | 9.92 | 0.0353877 |
| Sonnet 5.5 | [missing-refunds](runs/interactive-20261025T144215Z-sonnet-5.5/missing-refunds__pvGqtKC) | 1 | 18 | 58.55 | 1.32 | 0.0287056 |
| Sonnet 5.5 | [partial-refund](runs/interactive-20261025T144215Z-sonnet-5.5/partial-refund__Y9dgyoU) | 1 | 19 | 45.17 | 1.24 | 0.0246388 |
| Sol 6.1 | [daily-breakdown](runs/interactive-20261025T144215Z-sol-6.1/daily-breakdown__CnNoe3R) | 1 | 9 | 62.85 | 9.90 | 0.0282500 |
| Sol 6.1 | [missing-refunds](runs/interactive-20261025T144215Z-sol-6.1/missing-refunds__yy32btS) | 1 | 9 | 74.88 | 1.27 | 0.0312328 |
| Sol 6.1 | [partial-refund](runs/interactive-20261025T144215Z-sol-6.1/partial-refund__ChuGMJB) | 1 | 9 | 65.15 | 1.36 | 0.0243015 |

All four daily-breakdown solutions returned **160 / 160 USD** for the two page sizes. Tool calls
count unique coding agent tool IDs. Execution time includes the dialogue. Verification is timed
separately. User cost is the saved LiteLLM estimate for the synthetic user. Coding agent costs and
LLM call counts are unknown.

The comparison varies each model together with its harness. This small sample illustrates the
evaluation method and cannot establish a model ranking. The earlier regrade with Luna in both roles
is a separate experiment.

After following the [README import instructions](README.md), open the `coding-agent-demo` experiment
in local MLflow. Select **All time** and filter by the series tag.

```text
tags.harbor.series = 'sonnet-user-20261025T143322Z'
```

Add `AND params.task = 'daily-breakdown'` to compare four runs on that task. The importer assigns
the series tags automatically. Reimporting into the same database preserves run and trace IDs.

The [series manifest](runs/sonnet-user-20261025T143322Z.json) records the models, metrics, persona
checks, and historical task checksums. The
[source snapshot](runs/sources/sonnet-user-20261025T143322Z) contains the benchmark and
configurations used in the series. Export transformations and SHA-256 hashes are recorded in the
[public manifest](runs/public-manifest.json).
