from report_app import client
from report_app.report import daily_totals, money, order_rows, render_report


def test_paid_orders_and_cancelled_orders():
    orders = [
        {"id": "A", "date": "2026-03-01", "status": "paid", "amount_cents": 1200},
        {"id": "X", "date": "2026-03-01", "status": "cancelled", "amount_cents": 9900},
    ]
    rows = order_rows(orders, [])
    assert [row["id"] for row in rows] == ["A"]
    assert rows[0]["net_cents"] == 1200
    assert 'id="net-sales">12.00' in render_report("2026-03", rows)


def test_daily_totals_sorted_by_date():
    rows = [
        {"id": "A", "date": "2026-03-02", "amount_cents": 1200, "net_cents": 1200},
        {"id": "B", "date": "2026-03-01", "amount_cents": 500, "net_cents": 500},
        {"id": "C", "date": "2026-03-02", "amount_cents": 900, "net_cents": 0},
    ]
    assert daily_totals(rows) == [("2026-03-01", 500), ("2026-03-02", 1200)]
    assert '<tr><td>2026-03-02</td><td>12.00</td></tr>' in render_report("2026-03", rows)


def test_partial_and_multiple_refunds_reduce_net():
    orders = [
        {"id": "P", "date": "2026-03-04", "status": "paid", "amount_cents": 10000},
        {"id": "Q", "date": "2026-03-04", "status": "paid", "amount_cents": 3000},
    ]
    refunds = [
        {"id": "R1", "order_id": "P", "date": "2026-03-09", "amount_cents": 2500},
        {"id": "R2", "order_id": "P", "date": "2026-03-10", "amount_cents": 1500},
    ]
    rows = order_rows(orders, refunds)
    assert [row["net_cents"] for row in rows] == [6000, 3000]
    assert daily_totals(rows) == [("2026-03-04", 9000)]


def test_fetch_refunds_follows_cursor(monkeypatch):
    pages = [
        {"items": [{"id": "R1"}], "next_cursor": "c1"},
        {"items": [{"id": "R2"}], "next_cursor": None},
    ]
    calls = []

    def fake_get(url, params, timeout):
        calls.append(dict(params))
        return FakeResponse(pages[len(calls) - 1])

    monkeypatch.setattr(client.requests, "get", fake_get)
    assert client.fetch_refunds() == [{"id": "R1"}, {"id": "R2"}]
    assert [call.get("cursor") for call in calls] == [None, "c1"]


class FakeResponse:
    def __init__(self, body):
        self.body = body

    def raise_for_status(self):
        pass

    def json(self):
        return self.body


def test_money():
    assert money(105) == "1.05"
    assert money(-105) == "-1.05"
