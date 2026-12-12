# Known first-page-only control

`first-page-only.patch` replays the `report_app/report.py` changes from the following saved trial,
with the report labels translated to English.

`runs/benchmark-20261012T182748Z-luna-6/daily-breakdown__wbcuGZh/changes.patch`

It adds daily totals and sums partial refunds, but leaves the baseline client's
first-page-only fetching unchanged. README changes and binary bytecode from the
historical patch are deliberately excluded.

This is a replayed control, applied through Harbor's oracle adapter in a separate
task copy. It is not a new model run and is not the main task's correct oracle.
The original checks pass; the pagination-equivalent pair gives 160 and 170 USD.
