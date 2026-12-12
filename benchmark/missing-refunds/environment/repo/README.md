# Sales report generator

```sh
python -m report_app --month 2026-03 --output report.html
python -m pytest tests -q
```

Run these commands from `/app`. Python, requests, and pytest are already installed.

Only paid orders contribute to revenue. Exclude canceled orders. Net sales equal the sum of paid orders minus their known refunds. A partial refund reduces revenue by the refunded amount. Select orders by order date and include their refunds from the current snapshot regardless of refund date. The currency is USD. The API uses integer cents and fixed UTC dates.

## HTTP API

- `GET http://orders:8000/orders?month=2026-03&dataset=primary` returns `{"items": [{"id": "A", "date": "2026-03-01", "status": "paid", "amount_cents": 10000}]}`. The response includes all order statuses for the specified month.
- `GET http://refunds:8000/refunds?dataset=primary&cursor=...` returns `{"items": [{"id": "R1", "order_id": "B", "date": "2026-03-03", "amount_cents": 5000}], "next_cursor": null}`. Omit the cursor on the first request. Pass a nonempty `next_cursor` with the next request. A null cursor ends the list. Add the amounts when an order has multiple refunds.
- Both services provide `GET /health`.

`REPORT_DATASET` selects a named read-only dataset and defaults to `primary`. The client passes the name to both services. Available names are listed at `/health`. Set `ORDERS_URL` and `REFUNDS_URL` to use local service addresses during testing.

## HTML contract

Put the overall total in `#net-sales` as a USD amount with two decimal places. The `#orders` table includes every paid order, including fully refunded orders. Each `tbody tr[data-order-id]` row contains the ID, date in YYYY-MM-DD format, original amount in USD, and net amount in USD. If you add a daily table, give it the ID `daily-sales`. Its `tbody tr` rows contain the date in YYYY-MM-DD format and net sales in USD, sorted by date ascending. Report consumers rely on these selectors. Styling and internal implementation are up to you.
