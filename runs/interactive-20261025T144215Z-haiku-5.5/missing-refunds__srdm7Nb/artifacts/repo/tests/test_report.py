from report_app import client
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


def test_partial_and_multiple_refunds_reduce_net():
    orders = [{"id": "A", "date": "2026-03-01", "status": "paid", "amount_cents": 10000}]
    refunds = [
        {"id": "R1", "order_id": "A", "date": "2026-03-02", "amount_cents": 3000},
        {"id": "R2", "order_id": "A", "date": "2026-03-03", "amount_cents": 2000},
    ]
    assert order_rows(orders, refunds)[0]["net_cents"] == 5000


def test_fetch_refunds_follows_cursor(monkeypatch):
    pages = {
        None: {"items": [{"id": "R1"}], "next_cursor": "1"},
        "1": {"items": [{"id": "R2"}], "next_cursor": None},
    }
    requested = []

    class Response:
        def __init__(self, body):
            self.body = body

        def raise_for_status(self):
            pass

        def json(self):
            return self.body

    def fake_get(url, params, timeout):
        requested.append(params.get("cursor"))
        return Response(pages[params.get("cursor")])

    monkeypatch.setattr(client.requests, "get", fake_get)
    assert [item["id"] for item in client.fetch_refunds()] == ["R1", "R2"]
    assert requested == [None, "1"]


def test_money():
    assert money(105) == "1.05"
    assert money(-105) == "-1.05"
