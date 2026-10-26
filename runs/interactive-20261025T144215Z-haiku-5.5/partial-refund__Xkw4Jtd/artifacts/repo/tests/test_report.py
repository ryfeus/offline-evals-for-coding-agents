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
    orders = [
        {"id": "B", "date": "2026-03-02", "status": "paid", "amount_cents": 10000},
        {"id": "C", "date": "2026-03-02", "status": "paid", "amount_cents": 5000},
    ]
    refunds = [
        {"id": "R1", "order_id": "B", "date": "2026-03-03", "amount_cents": 3000},
        {"id": "R2", "order_id": "B", "date": "2026-03-04", "amount_cents": 1500},
    ]
    rows = {row["id"]: row for row in order_rows(orders, refunds)}
    assert rows["B"]["net_cents"] == 5500
    assert rows["C"]["net_cents"] == 5000


def test_full_refund_gives_zero_net():
    orders = [{"id": "B", "date": "2026-03-02", "status": "paid", "amount_cents": 10000}]
    refunds = [{"id": "R1", "order_id": "B", "date": "2026-03-03", "amount_cents": 10000}]
    assert order_rows(orders, refunds)[0]["net_cents"] == 0


def test_money():
    assert money(105) == "1.05"
    assert money(-105) == "-1.05"
