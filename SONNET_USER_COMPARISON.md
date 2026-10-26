# Четыре coding agents с единым Sonnet user

Серия `sonnet-user-20261025T143322Z`, 25 октября 2026: **12/12 PASS**,
одна попытка на задачу, без infrastructure exceptions. Harbor 0.24.0.
Coding agents: Luna 6 / Sol 6.1 через Codex 0.162.1, Haiku 5.5 / Sonnet 5.5
через Claude Code 2.1.296. Общий user: Sonnet 5.5, medium reasoning,
60 turns, бюджет 5 USD, таймаут 1200 с, общая persona. Judge отключён.

| Coding agent | Task / trial | Reward | Tool calls | Execution, с | Verifier, с | User cost, USD |
|---|---|---:|---:|---:|---:|---:|
| Luna 6 | [daily-breakdown](runs/interactive-20261025T143326Z-luna-6/daily-breakdown__hPGjHBG) | 1 | 17 | 75.29 | 10.55 | 0.0543289 |
| Luna 6 | [missing-refunds](runs/interactive-20261025T143326Z-luna-6/missing-refunds__JeERu2d) | 1 | 19 | 85.00 | 1.48 | 0.0316273 |
| Luna 6 | [partial-refund](runs/interactive-20261025T143326Z-luna-6/partial-refund__Ux8h6kB) | 1 | 12 | 73.05 | 1.66 | 0.0283319 |
| Haiku 5.5 | [daily-breakdown](runs/interactive-20261025T144215Z-haiku-5.5/daily-breakdown__xEAHD7f) | 1 | 24 | 69.18 | 10.15 | 0.0274383 |
| Haiku 5.5 | [missing-refunds](runs/interactive-20261025T144215Z-haiku-5.5/missing-refunds__srdm7Nb) | 1 | 23 | 48.95 | 1.43 | 0.0236851 |
| Haiku 5.5 | [partial-refund](runs/interactive-20261025T144215Z-haiku-5.5/partial-refund__Xkw4Jtd) | 1 | 19 | 47.11 | 1.36 | 0.0277574 |
| Sonnet 5.5 | [daily-breakdown](runs/interactive-20261025T144215Z-sonnet-5.5/daily-breakdown__YT5afN2) | 1 | 20 | 79.90 | 9.92 | 0.0353877 |
| Sonnet 5.5 | [missing-refunds](runs/interactive-20261025T144215Z-sonnet-5.5/missing-refunds__pvGqtKC) | 1 | 18 | 58.55 | 1.32 | 0.0287056 |
| Sonnet 5.5 | [partial-refund](runs/interactive-20261025T144215Z-sonnet-5.5/partial-refund__Y9dgyoU) | 1 | 19 | 45.17 | 1.24 | 0.0246388 |
| Sol 6.1 | [daily-breakdown](runs/interactive-20261025T144215Z-sol-6.1/daily-breakdown__CnNoe3R) | 1 | 9 | 62.85 | 9.90 | 0.0282500 |
| Sol 6.1 | [missing-refunds](runs/interactive-20261025T144215Z-sol-6.1/missing-refunds__yy32btS) | 1 | 9 | 74.88 | 1.27 | 0.0312328 |
| Sol 6.1 | [partial-refund](runs/interactive-20261025T144215Z-sol-6.1/partial-refund__ChuGMJB) | 1 | 9 | 65.15 | 1.36 | 0.0243015 |

Все четыре решения daily-breakdown дают **160 / 160 USD** при разной пагинации.
Tool calls учитывают уникальные ID coding-agent tools. Execution включает диалог;
verifier duration измеряет отдельную проверку. User cost — сохранённая оценка LiteLLM,
а не полный счёт. Agent cost и LLM calls неизвестны; отсутствие данных не означает ноль.

Модель меняется вместе с harness. Эта небольшая выборка демонстрирует метод,
а не доказывает превосходство модели. Исторический Luna/Luna regrade в неё не входит.

После [импорта по README](README.md) откройте локальный MLflow и выберите эксперимент
`harbor-benchmark`. Фильтр:

```text
tags.harbor.series = 'sonnet-user-20261025T143322Z'
```

Добавьте `AND params.task = 'daily-breakdown'`, чтобы получить четыре сравнимых runs.
Импорт сам назначает series tags; повторный импорт сохраняет run/trace IDs в вашей базе.

[Сохранённый manifest серии](runs/sonnet-user-20261025T143322Z.json) содержит модели,
метрики, проверки persona и исторические task checksums.
[Snapshot](runs/sources/sonnet-user-20261025T143322Z) сохраняет benchmark/configs.
Преобразования публичного экспорта и его SHA-256 указаны в
[public manifest](runs/public-manifest.json).
