---
name: validate-sales-report
description: Validate the generated sales-report HTML and CLI after implementing a report feature or fixing report calculations.
---

# Validate sales report changes

Use `/app/README.md` for the command and HTML contract. Run the report from `/app`:

```sh
python -m report_app --month 2026-03 --output /tmp/report.html
python -m pytest tests -q
```

The visible tests describe baseline behavior and rendering; passing them does
not establish that the requested business change is correct. For the current
request, derive a small expected result independently from the API records and
requirements, then compare it with the generated HTML. Keep arithmetic in integer
cents until formatting the result; HTML amounts use USD with two decimal places.

Check numeric values and the documented selectors, not just file creation or a
zero exit code. Preserve consumers' existing order-table and total selectors.
For a new view or a calculation change, include a small alternative example that
would fail if the observed result had been hardcoded. Keep expected numbers out
of the application implementation.

In the final answer, state the commands and observations actually checked.
Report an unavailable service as a validation blocker rather than a passing test.
