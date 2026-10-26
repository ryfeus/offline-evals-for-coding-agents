# Реальное решение Luna: PASS → FAIL

24 октября 2026. Harbor 0.24.0, Codex 0.162.1, Luna 6 в обеих ролях,
medium reasoning. Judge не вызывался.

| Проверка | Исходный trial | Regrade |
|---|---|---|
| Primary / alternate | PASS | PASS |
| Pagination invariance | Не было | FAIL: 160 / 170 USD |
| Reward | 1.0 | 0.0 |
| Infrastructure exception | Нет | Нет |

Luna добавила дневную таблицу и суммирование partial refunds, но оставила
одностраничное чтение возвратов. Пользователь затем подтвердил бизнес-правила.
Агент сообщил, что сам не запускал тесты; старые проверки Harbor прошли.
Новая проверка обнаружила пропущенный второй partial refund при page size 1.

- [Исходный результат](runs/interactive-live-regrade-20261024T152425Z-luna-6/daily-breakdown__giVzSJj/result.json).
- [Диалог](runs/interactive-live-regrade-20261024T152425Z-luna-6/daily-breakdown__giVzSJj/dialogue.md).
- [Сохранённое приложение](runs/interactive-live-regrade-20261024T152425Z-luna-6/daily-breakdown__giVzSJj/artifacts/repo/report_app/report.py).
- [Regrade](runs/interactive-live-regrade-20261024T152425Z-luna-6-regraded/daily-breakdown-luna-after/result.json).
- [Расхождение](runs/interactive-live-regrade-20261024T152425Z-luna-6-regraded/daily-breakdown-luna-after/verifier/pagination-invariance.json).
- [JUnit](runs/interactive-live-regrade-20261024T152425Z-luna-6-regraded/daily-breakdown-luna-after/verifier/junit.xml).
- [Snapshot исходной задачи](runs/sources/interactive-live-regrade-20261024T152425Z-luna-6).

Публичная копия содержит приложение для повторного regrade без private workspace.
Пути и metadata обезличены; хэши экспорта отдельно указаны в public manifest.
`changes.patch` также показывает удаления skill paths, исключённых при capture;
для просмотра решения используйте application snapshot.

[Как повторить без моделей](DEMO.md). Новые результаты создаются отдельными trials;
сохранённые измерения не переписываются.
