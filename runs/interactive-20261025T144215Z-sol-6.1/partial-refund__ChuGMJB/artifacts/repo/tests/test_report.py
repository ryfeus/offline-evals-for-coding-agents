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


def test_partial_multiple_and_full_refunds():
    orders = [
        {"id": "A", "date": "2026-03-01", "status": "paid", "amount_cents": 8750},
        {"id": "B", "date": "2026-03-02", "status": "paid", "amount_cents": 4321},
        {"id": "C", "date": "2026-03-02", "status": "paid", "amount_cents": 1500},
        {"id": "X", "date": "2026-03-02", "status": "cancelled", "amount_cents": 500},
    ]
    refunds = [
        {"order_id": "A", "date": "2026-03-03", "amount_cents": 1000},
        {"order_id": "A", "date": "2026-04-01", "amount_cents": 250},
        {"order_id": "C", "date": "2026-04-01", "amount_cents": 1500},
        {"order_id": "X", "date": "2026-03-03", "amount_cents": 500},
        {"order_id": "other-month", "date": "2026-03-03", "amount_cents": 9000},
    ]
    rows = order_rows(orders, refunds)
    assert [(row["id"], row["net_cents"]) for row in rows] == [
        ("A", 7500), ("B", 4321), ("C", 0)
    ]
    assert 'id="net-sales">118.21' in render_report("2026-03", rows)
