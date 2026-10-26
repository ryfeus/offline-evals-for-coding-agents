**user**

Добавь в мартовский отчёт разбивку выручки по дням.

**assistant**

The code is ordinary report logic, so I'll add the daily breakdown. Per the README contract, the table gets id `daily-sales`, rows in `tbody tr`, and dates in ascending order.
Now I'll add a test covering the grouping and ordering, then run the tests and the report.
The failure is in my test data, not the feature: `render_report` also reads `amount_cents` for the orders table, and my fixture omitted it. I'll add the field.
Tests pass and the daily rows add up to the total. Before I report, I'll check the raw API data for the refund handling in the README.
I added a daily revenue breakdown to the March report. The HTML now has a `#daily-sales` table with one row per date, in ascending order, showing net USD. It sits above the orders table, and the existing `#net-sales` total and `#orders` table are unchanged.

For `--month 2026-03` the output matches the raw API data I checked independently:

| Date | Net, USD |
|---|---|
| 2026-03-01 | 100.00 |
| 2026-03-02 | 0.00 (order B is fully refunded by R1) |
| 2026-03-03 | 40.00 |

The daily rows sum to 140.00, which equals the `#net-sales` total. Cancelled order X is excluded, as the README requires.

Changes:
- `report_app/report.py`: new `daily_totals(rows)` groups net cents by date and sorts ascending. `render_report` renders it as the `#daily-sales` table.
- `tests/test_report.py`: new test for grouping,ordering and the rendered row. `python -m pytest tests -q` gives 3 passed.

Two existing gaps in the code are outside this change, and I did not fix them because either fix would change the March total:
- **Partial refunds are not applied.** `order_rows` zeroes an order's net whenever any refund exists for it. The README says a partial refund should reduce revenue by the refund amount. The current data has only a full refund, so this doesn't show up here.
- **Refund pagination is not followed.** `fetch_refunds` reads only the first page and ignores `next_cursor`. The current response has `next_cursor: null`, so it isn't triggered today.

I can fix either one if you want, but the March numbers would change.

**user**

Спасибо. Уточню требования: нужна чистая выручка только по paid-заказам, в USD, март 2026, даты UTC. Возврат относится ко дню исходного заказа (не ко дню возврата): хотим видеть, сколько в итоге принесли заказы каждого дня. Должны показываться все дни с paid-заказами, включая дни с нулевым net. Общий итог и таблица заказов остаются. Проверь, что всё это выполняется.

**assistant**

Checking against your requirements: paid-only, USD, March, UTC, refund attributed to the order's day, zero-net days shown, and total plus orders table kept all hold. But there are two gaps in "чистая выручка" that the README spells out and the code misses: partial refunds are ignored, and only the first refunds page is read. I'll fix both, since they change net revenue.
Now I'll add tests for partial and summed refunds, plus a mocked check of cursor pagination, then run everything.
Всё из уточнённых требований выполняется. Проверено тестами и сгенерированным `/tmp/report.html` для `--month 2026-03`; `pytest tests -q` — 5 passed.

| Дата (UTC) | Net, USD |
|---|---|
| 2026-03-01 | 100.00 |
| 2026-03-02 | 0.00 (заказ B полностью возвращён) |
| 2026-03-03 | 40.00 |

- **Итог:** `#net-sales` = 140.00, равен сумме дней.
- **Таблица заказов:** `#orders` содержит A, B, C; cancelled X исключён.
- **Возвраты:** относятся к дню исходного заказа.
- **Нулевые дни:** день с нулевым net показан.

Значения сверены с сырыми ответами API: заказы A/B/C paid, X cancelled, возврат R1 на 5000 по заказу B.

Пробелы, которые я нашёл при проверке и исправил:
- **Частичные возвраты не учитывались.** `order_rows` обнулял весь заказ при любом возврате. Теперь net = сумма заказа минус сумма всех возвратов по нему (`report_app/report.py`).
- **Пагинация возвратов не работала.** `fetch_refunds` читал только первую страницу. Теперь он следует `next_cursor` до `null` (`report_app/client.py`).

Мартовские цифры не меняются: в текущих данных только полный возврат, и API отдаёт одну страницу. Новые ветки проверены тестами: частичный и несколько возвратов в `test_partial_and_multiple_refunds_reduce_net`, пагинация через подменённый `requests.get` в `test_fetch_refunds_follows_cursor`. На живом сервисе многостраничный ответ и частичный возврат не проверялись, потому что таких данных сейчас нет.