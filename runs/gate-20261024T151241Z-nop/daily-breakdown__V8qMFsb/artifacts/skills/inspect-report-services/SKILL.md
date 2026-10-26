---
name: inspect-report-services
description: Inspect the orders and refunds HTTP services when diagnosing report data or checking API assumptions while changing the reporting application.
---

# Inspect report services

Work from `/app`. Read its README for the API contract; the services are separate
containers, so use `ORDERS_URL` and `REFUNDS_URL`, not localhost.

Use `/health` to check availability and discover the dataset names. Select a
returned name with `REPORT_DATASET` and use that same dataset for both services
and the report command. The API data is read-only; investigate through HTTP.

For a report discrepancy, keep a small evidence trail: the request parameters,
relevant response fields, and the corresponding order rows in the generated HTML.
Distinguish a failed HTTP request from a successful response with unexpected data.
If comparing datasets, inspect their records before attributing a difference to
application logic. Do not change service data to make the report pass.

Preserve the URLs, dataset selection, and month in any reproduction command so
someone else can repeat the observation. Explain conclusions using the observed
responses rather than assuming the backend's implementation.
