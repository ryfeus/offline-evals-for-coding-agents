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


def test_money():
    assert money(105) == "1.05"
    assert money(-105) == "-1.05"


def test_partial_refunds_and_daily_totals():
    orders = [
        {"id": "B", "date": "2026-03-02", "status": "paid", "amount_cents": 10000},
        {"id": "A", "date": "2026-03-01", "status": "paid", "amount_cents": 1000},
        {"id": "C", "date": "2026-03-02", "status": "paid", "amount_cents": 500},
    ]
    refunds = [
        {"id": "R1", "order_id": "B", "amount_cents": 2000},
        {"id": "R2", "order_id": "B", "amount_cents": 1000},
        {"id": "R3", "order_id": "C", "amount_cents": 500},
    ]
    rows = order_rows(orders, refunds)
    assert [r["net_cents"] for r in rows] == [7000, 1000, 0]
    assert daily_totals(rows) == [("2026-03-01", 1000), ("2026-03-02", 7000)]
    html = render_report("2026-03", rows)
    assert 'id="daily-sales"' in html
    assert "<tr><td>2026-03-02</td><td>70.00</td></tr>" in html


def test_zero_net_day_is_kept_and_refund_date_ignored():
    orders = [
        {"id": "A", "date": "2026-03-05", "status": "paid", "amount_cents": 500},
        {"id": "B", "date": "2026-03-06", "status": "paid", "amount_cents": 900},
        {"id": "X", "date": "2026-03-07", "status": "cancelled", "amount_cents": 700},
    ]
    refunds = [{"id": "R", "order_id": "A", "date": "2026-03-20", "amount_cents": 500}]
    rows = order_rows(orders, refunds)
    assert daily_totals(rows) == [("2026-03-05", 0), ("2026-03-06", 900)]
    html = render_report("2026-03", rows)
    assert "<tr><td>2026-03-05</td><td>0.00</td></tr>" in html
    assert "2026-03-07" not in html
