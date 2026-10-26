from html import escape


def order_rows(orders, refunds):
    refunded = {}
    seen = set()
    for refund in refunds:
        key = tuple(sorted((key, value) for key, value in refund.items() if key != "id"))
        if key in seen:
            continue
        seen.add(key)
        refunded[refund["order_id"]] = refunded.get(refund["order_id"], 0) + refund["amount_cents"]
    return [
        {**order, "net_cents": order["amount_cents"] - refunded.get(order["id"], 0)}
        for order in orders
        if order["status"] == "paid"
    ]


def money(cents):
    sign = "-" if cents < 0 else ""
    dollars, remainder = divmod(abs(cents), 100)
    return f"{sign}{dollars}.{remainder:02d}"


def render_report(month, rows):
    total = sum(row["net_cents"] for row in rows)
    table = "".join(
        f'<tr data-order-id="{escape(row["id"], quote=True)}">'
        f'<td>{escape(row["id"])}</td><td>{escape(row["date"])}</td>'
        f'<td>{money(row["amount_cents"])}</td><td>{money(row["net_cents"])}</td></tr>'
        for row in rows
    )
    days = {}
    for row in rows:
        days[row["date"]] = days.get(row["date"], 0) + row["net_cents"]
    daily = "".join(
        f"<tr><td>{escape(day)}</td><td>{money(amount)}</td></tr>"
        for day, amount in sorted(days.items())
    )
    return (
        '<!doctype html><html lang="ru"><meta charset="utf-8">'
        '<title>Отчёт о продажах</title><body>'
        f'<h1>Продажи за {escape(month)}</h1>'
        f'<p>Чистая выручка, USD: <strong id="net-sales">{money(total)}</strong></p>'
        '<table id="orders"><thead><tr><th>Заказ</th><th>Дата</th>'
        '<th>Сумма, USD</th><th>Net, USD</th></tr></thead>'
        f'<tbody>{table}</tbody></table>'
        '<h2>Выручка по дням</h2><table id="daily-sales">'
        '<thead><tr><th>Дата</th><th>Net, USD</th></tr></thead>'
        f'<tbody>{daily}</tbody></table></body></html>' 
    )
