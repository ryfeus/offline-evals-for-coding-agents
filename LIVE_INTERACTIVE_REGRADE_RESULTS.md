# Luna's saved solution went from PASS to FAIL

On October 24, 2026, Luna 6 played both roles in an interactive trial using Harbor 0.24.0, Codex
0.162.1, and medium reasoning. The judge was disabled.

| Check | Original trial | Regrade |
|---|---|---|
| Primary / alternate | PASS | PASS |
| Pagination invariance | Absent | FAIL (160 / 170 USD) |
| Reward | 1.0 | 0.0 |
| Infrastructure exception | None | None |

Luna added the daily table and summed partial refunds. The client still read only the first page of
refunds. The user then confirmed the business rules. The agent reported that it had skipped testing.
Harbor's original checks passed. The new check caught a missing second partial refund when the page
size was one.

- [Original result](runs/interactive-live-regrade-20261024T152425Z-luna-6/daily-breakdown__giVzSJj/result.json)
- [Dialogue](runs/interactive-live-regrade-20261024T152425Z-luna-6/daily-breakdown__giVzSJj/dialogue.md)
- [Saved application](runs/interactive-live-regrade-20261024T152425Z-luna-6/daily-breakdown__giVzSJj/artifacts/repo/report_app/report.py)
- [Regrade](runs/interactive-live-regrade-20261024T152425Z-luna-6-regraded/daily-breakdown-luna-after/result.json).
- [Pagination mismatch](runs/interactive-live-regrade-20261024T152425Z-luna-6-regraded/daily-breakdown-luna-after/verifier/pagination-invariance.json)
- [JUnit](runs/interactive-live-regrade-20261024T152425Z-luna-6-regraded/daily-breakdown-luna-after/verifier/junit.xml).
- [Original task snapshot](runs/sources/interactive-live-regrade-20261024T152425Z-luna-6)

The public export includes the application needed to regrade this trial independently of the private
workspace. Paths and metadata are anonymized. The public manifest records the export hashes
separately. Use the application snapshot to inspect the solution because `changes.patch` also shows
deletions of skill paths omitted during capture.

Regrading creates a separate trial for each new result, preserving the recorded measurements.
[Regrading without model calls](DEMO.md).
