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


def test_partial_and_multiple_refunds_from_current_snapshot():
    orders = [
        {"id": "A", "date": "2026-03-01", "status": "paid", "amount_cents": 1200},
        {"id": "B", "date": "2026-03-02", "status": "paid", "amount_cents": 700},
        {"id": "C", "date": "2026-03-02", "status": "paid", "amount_cents": 350},
        {"id": "X", "date": "2026-03-02", "status": "cancelled", "amount_cents": 900},
    ]
    refunds = [
        {"order_id": "A", "date": "2026-03-03", "amount_cents": 125},
        {"order_id": "A", "date": "2026-04-01", "amount_cents": 275},
        {"order_id": "B", "date": "2026-04-01", "amount_cents": 700},
        {"order_id": "X", "date": "2026-03-03", "amount_cents": 900},
        {"order_id": "outside-month", "date": "2026-03-03", "amount_cents": 5000},
    ]
    rows = order_rows(orders, refunds)
    assert [(row["id"], row["net_cents"]) for row in rows] == [
        ("A", 800), ("B", 0), ("C", 350),
    ]
    html = render_report("2026-03", rows)
    assert 'id="net-sales">11.50' in html
    assert '<tr data-order-id="A"><td>A</td><td>2026-03-01</td><td>12.00</td><td>8.00</td></tr>' in html
    assert '<tr data-order-id="B"><td>B</td><td>2026-03-02</td><td>7.00</td><td>0.00</td></tr>' in html
