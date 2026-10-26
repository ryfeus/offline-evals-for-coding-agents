from report_app.report import money, order_rows, render_report


def test_paid_orders_and_cancelled_orders():
    orders = [
        {"id": "A", "date": "2026-03-01", "status": "paid", "amount_cents": 1200},
        {"id": "X", "date": "2026-03-01", "status": "cancelled", "amount_cents": 9900},
    ]
    rows = order_rows(orders, [])
    assert [row["id"] for row in rows] == ["A"]
    assert rows[0]["net_cents"] == 1200
    assert 'id="net-sales">12.00' in render_report("2026-03", rows)


def test_money():
    assert money(105) == "1.05"
    assert money(-105) == "-1.05"


def test_partial_full_and_unrelated_refunds():
    orders = [
        {"id": "A", "date": "2026-03-01", "status": "paid", "amount_cents": 8750},
        {"id": "B", "date": "2026-03-02", "status": "paid", "amount_cents": 4321},
        {"id": "C", "date": "2026-03-03", "status": "paid", "amount_cents": 1500},
        {"id": "X", "date": "2026-03-04", "status": "cancelled", "amount_cents": 9000},
    ]
    refunds = [
        {"order_id": "A", "date": "2026-03-05", "amount_cents": 1000},
        {"order_id": "A", "date": "2026-04-01", "amount_cents": 250},
        {"order_id": "B", "date": "2026-04-02", "amount_cents": 4321},
        {"order_id": "X", "date": "2026-03-05", "amount_cents": 9000},
        {"order_id": "outside-month", "date": "2026-03-05", "amount_cents": 9999},
    ]

    rows = order_rows(orders, refunds)

    assert [(row["id"], row["net_cents"]) for row in rows] == [
        ("A", 7500), ("B", 0), ("C", 1500)
    ]
    assert [row["amount_cents"] for row in rows] == [8750, 4321, 1500]
    html = render_report("2026-03", rows)
    assert 'id="net-sales">90.00' in html
    assert 'data-order-id="B"' in html


def test_fetch_all_refund_pages(monkeypatch):
    from report_app.client import fetch_refunds

    monkeypatch.setenv("REPORT_DATASET", "example")
    monkeypatch.setenv("REFUNDS_URL", "http://refunds.example")
    pages = [
        {"items": [{"order_id": "A", "amount_cents": 1000}], "next_cursor": "page-2"},
        {"items": [{"order_id": "A", "amount_cents": 250}], "next_cursor": None},
    ]
    calls = []

    class Response:
        def __init__(self, page):
            self.page = page

        def raise_for_status(self):
            pass

        def json(self):
            return self.page

    def get(url, params, timeout):
        calls.append((url, dict(params), timeout))
        return Response(pages[len(calls) - 1])

    monkeypatch.setattr("report_app.client.requests.get", get)
    assert fetch_refunds() == [
        {"order_id": "A", "amount_cents": 1000},
        {"order_id": "A", "amount_cents": 250},
    ]
    assert calls == [
        ("http://refunds.example/refunds", {"dataset": "example"}, 5),
        ("http://refunds.example/refunds", {"dataset": "example", "cursor": "page-2"}, 5),
    ]
