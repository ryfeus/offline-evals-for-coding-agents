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


def test_partial_and_multiple_refunds():
    orders = [
        {"id": "B", "date": "2026-03-02", "status": "paid", "amount_cents": 10000},
        {"id": "C", "date": "2026-03-03", "status": "paid", "amount_cents": 5000},
    ]
    refunds = [
        {"id": "R1", "order_id": "B", "date": "2026-03-03", "amount_cents": 5000},
        {"id": "R2", "order_id": "B", "date": "2026-03-04", "amount_cents": 1000},
        {"id": "R3", "order_id": "C", "date": "2026-03-04", "amount_cents": 5000},
    ]
    rows = order_rows(orders, refunds)
    assert [row["net_cents"] for row in rows] == [4000, 0]
    assert 'id="net-sales">40.00' in render_report("2026-03", rows)


def test_money():
    assert money(105) == "1.05"
    assert money(-105) == "-1.05"
