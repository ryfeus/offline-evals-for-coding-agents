from unittest.mock import Mock
from xml.etree import ElementTree

from report_app.client import fetch_refunds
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


def test_daily_sales_with_multiple_refunds():
    orders = [
        {"id": "B", "date": "2026-03-02", "status": "paid", "amount_cents": 5000},
        {"id": "A", "date": "2026-03-01", "status": "paid", "amount_cents": 1200},
        {"id": "C", "date": "2026-03-02", "status": "paid", "amount_cents": 345},
        {"id": "D", "date": "2026-03-03", "status": "paid", "amount_cents": 700},
        {"id": "X", "date": "2026-03-04", "status": "cancelled", "amount_cents": 9900},
    ]
    refunds = [
        {"order_id": "B", "date": "2026-04-01", "amount_cents": 2000},
        {"order_id": "B", "date": "2026-04-02", "amount_cents": 1000},
        {"order_id": "D", "date": "2026-03-03", "amount_cents": 700},
        {"order_id": "outside", "date": "2026-03-01", "amount_cents": 9999},
    ]
    rows = order_rows(orders, refunds)
    html = render_report("2026-03", rows)
    # Parse the body separately because the HTML meta tag is not XML.
    body = ElementTree.fromstring(html[html.index("<body>"):html.index("</html>")])
    daily = body.find(".//table[@id='daily-sales']/tbody")
    assert [[cell.text for cell in row] for row in daily] == [
        ["2026-03-01", "12.00"],
        ["2026-03-02", "23.45"],
        ["2026-03-03", "0.00"],
    ]
    assert body.find(".//*[@id='net-sales']").text == "35.45"
    assert body.find(".//tr[@data-order-id='D']/td[4]").text == "0.00"
    assert body.find(".//tr[@data-order-id='B']/td[4]").text == "20.00"


def test_refunds_pagination(monkeypatch):
    monkeypatch.setenv("REFUNDS_URL", "http://refunds.test")
    monkeypatch.setenv("REPORT_DATASET", "example")
    first = {"order_id": "B", "amount_cents": 2000}
    second = {"order_id": "B", "amount_cents": 1000}
    responses = [
        Mock(json=Mock(return_value={"items": [first], "next_cursor": "next"})),
        Mock(json=Mock(return_value={"items": [second], "next_cursor": None})),
    ]
    get = Mock(side_effect=responses)
    monkeypatch.setattr("report_app.client.requests.get", get)
    assert fetch_refunds() == [first, second]
    assert [call.kwargs["params"] for call in get.call_args_list] == [
        {"dataset": "example"},
        {"dataset": "example", "cursor": "next"},
    ]
    for response in responses:
        response.raise_for_status.assert_called_once()


def test_empty_daily_sales():
    html = render_report("2026-03", [])
    assert 'id="net-sales">0.00' in html
    assert '<tbody></tbody>' in html
    assert 'id="daily-sales"' in html
