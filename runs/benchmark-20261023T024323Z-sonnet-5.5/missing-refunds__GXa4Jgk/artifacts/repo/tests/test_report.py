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


def test_partial_and_multiple_refunds_are_summed():
    orders = [{"id": "B", "date": "2026-03-02", "status": "paid", "amount_cents": 10000}]
    refunds = [
        {"id": "R1", "order_id": "B", "amount_cents": 2500},
        {"id": "R2", "order_id": "B", "amount_cents": 1000},
    ]
    assert order_rows(orders, refunds)[0]["net_cents"] == 6500
