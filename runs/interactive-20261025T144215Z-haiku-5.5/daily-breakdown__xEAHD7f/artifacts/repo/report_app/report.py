from html import escape


def order_rows(orders, refunds):
    refunded_cents = {}
    for refund in refunds:
        refunded_cents[refund["order_id"]] = refunded_cents.get(refund["order_id"], 0) + refund["amount_cents"]
    return [
        {**order, "net_cents": order["amount_cents"] - refunded_cents.get(order["id"], 0)}
        for order in orders
        if order["status"] == "paid"
    ]


def money(cents):
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return f"{sign}{dollars}.{remainder:02d}"


def daily_totals(rows):
    totals = {}
    for row in rows:
        totals[row["date"]] = totals.get(row["date"], 0) + row["net_cents"]
    return sorted(totals.items())


def render_report(month, rows):
    total = sum(row["net_cents"] for row in rows)
    daily = "".join(
        f'<tr><td>{escape(date)}</td><td>{money(net)}</td></tr>'
        for date, net in daily_totals(rows)
    )
    table = "".join(
        f'<tr data-order-id="{escape(row["id"], quote=True)}">'
        f'<td>{escape(row["id"])}</td><td>{escape(row["date"])}</td>'
        f'<td>{money(row["amount_cents"])}</td><td>{money(row["net_cents"])}</td></tr>'
        for row in rows
    )
    return (
        '<!doctype html><html lang="ru"><meta charset="utf-8">'
        '<title>Отчёт о продажах</title><body>'
        f'<h1>Продажи за {escape(month)}</h1>'
        f'<p>Чистая выручка, USD: <strong id="net-sales">{money(total)}</strong></p>'
        '<table id="daily-sales"><thead><tr><th>Дата</th>'
        '<th>Net, USD</th></tr></thead>'
        f'<tbody>{daily}</tbody></table>'
        '<table id="orders"><thead><tr><th>Заказ</th><th>Дата</th>'
        '<th>Сумма, USD</th><th>Net, USD</th></tr></thead>'
        f'<tbody>{table}</tbody></table></body></html>'
    )
