# Recorded PASS → FAIL rehearsal

On October 25, 2026, Luna's saved solution was regraded before and after enabling one assertion. The
rehearsal made no new model calls. See `VALIDATION.md` for the separate public export checks.

| Trial | Pytest | Reward | Totals (USD) |
|---|---|---:|---|
| [BEFORE](runs/presentation-e2e-20261025T125809Z/daily-breakdown-before) | 3 passed | 1 | 160 / 170 |
| [AFTER](runs/presentation-e2e-20261025T125809Z/daily-breakdown-after) | 2 passed, 1 failed | 0 | 160 / 170 |

Both runs completed without infrastructure exceptions. Enabling the pagination invariance assertion
was the only change. Both used the same application, with the source trial identified in the
configuration. For this archived pair, import the source before the regrades so MLflow can link the
verifier traces to the original trial without new model calls. [Setup instructions](README.md).

The MLflow database is local. Importing creates the run and trace IDs in your store.
[Demo walkthrough](DEMO.md).
