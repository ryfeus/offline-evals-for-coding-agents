# Сохранённые результаты

> Архив предыдущего экспорта. Актуальная общая подборка Harbor/MLflow и native reviews — в [DEMO.md](DEMO.md).

Публичная выборка: **10 jobs, 23 trials**. Это выбранные демонстрационные примеры,
а не полный архив всех экспериментов. Успешные и неуспешные контроли сохранены.

| Job / trial | Назначение | Reward |
|---|---|---:|
| [gate-20261024T151241Z-oracle / daily-breakdown__2mg5mn7](runs/gate-20261024T151241Z-oracle/daily-breakdown__2mg5mn7) | Контроль | 1 |
| [gate-20261024T151241Z-oracle / missing-refunds__fuoX8Ux](runs/gate-20261024T151241Z-oracle/missing-refunds__fuoX8Ux) | Контроль | 1 |
| [gate-20261024T151241Z-oracle / partial-refund__HVxu8Z3](runs/gate-20261024T151241Z-oracle/partial-refund__HVxu8Z3) | Контроль | 1 |
| [gate-20261024T151241Z-nop / daily-breakdown__V8qMFsb](runs/gate-20261024T151241Z-nop/daily-breakdown__V8qMFsb) | Контроль | 0 |
| [gate-20261024T151241Z-nop / missing-refunds__kT5bchS](runs/gate-20261024T151241Z-nop/missing-refunds__kT5bchS) | Контроль | 0 |
| [gate-20261024T151241Z-nop / partial-refund__DcDLB2K](runs/gate-20261024T151241Z-nop/partial-refund__DcDLB2K) | Контроль | 0 |
| [gate-20261024T151241Z-hardcoded / hardcoded-total__RmN4n7F](runs/gate-20261024T151241Z-hardcoded/hardcoded-total__RmN4n7F) | Контроль | 0 |
| [interactive-20261025T143326Z-luna-6 / daily-breakdown__hPGjHBG](runs/interactive-20261025T143326Z-luna-6/daily-breakdown__hPGjHBG) | Общий Sonnet user | 1 |
| [interactive-20261025T143326Z-luna-6 / missing-refunds__JeERu2d](runs/interactive-20261025T143326Z-luna-6/missing-refunds__JeERu2d) | Общий Sonnet user | 1 |
| [interactive-20261025T143326Z-luna-6 / partial-refund__Ux8h6kB](runs/interactive-20261025T143326Z-luna-6/partial-refund__Ux8h6kB) | Общий Sonnet user | 1 |
| [interactive-20261025T144215Z-haiku-5.5 / daily-breakdown__xEAHD7f](runs/interactive-20261025T144215Z-haiku-5.5/daily-breakdown__xEAHD7f) | Общий Sonnet user | 1 |
| [interactive-20261025T144215Z-haiku-5.5 / missing-refunds__srdm7Nb](runs/interactive-20261025T144215Z-haiku-5.5/missing-refunds__srdm7Nb) | Общий Sonnet user | 1 |
| [interactive-20261025T144215Z-haiku-5.5 / partial-refund__Xkw4Jtd](runs/interactive-20261025T144215Z-haiku-5.5/partial-refund__Xkw4Jtd) | Общий Sonnet user | 1 |
| [interactive-20261025T144215Z-sonnet-5.5 / daily-breakdown__YT5afN2](runs/interactive-20261025T144215Z-sonnet-5.5/daily-breakdown__YT5afN2) | Общий Sonnet user | 1 |
| [interactive-20261025T144215Z-sonnet-5.5 / missing-refunds__pvGqtKC](runs/interactive-20261025T144215Z-sonnet-5.5/missing-refunds__pvGqtKC) | Общий Sonnet user | 1 |
| [interactive-20261025T144215Z-sonnet-5.5 / partial-refund__Y9dgyoU](runs/interactive-20261025T144215Z-sonnet-5.5/partial-refund__Y9dgyoU) | Общий Sonnet user | 1 |
| [interactive-20261025T144215Z-sol-6.1 / daily-breakdown__CnNoe3R](runs/interactive-20261025T144215Z-sol-6.1/daily-breakdown__CnNoe3R) | Общий Sonnet user | 1 |
| [interactive-20261025T144215Z-sol-6.1 / missing-refunds__yy32btS](runs/interactive-20261025T144215Z-sol-6.1/missing-refunds__yy32btS) | Общий Sonnet user | 1 |
| [interactive-20261025T144215Z-sol-6.1 / partial-refund__ChuGMJB](runs/interactive-20261025T144215Z-sol-6.1/partial-refund__ChuGMJB) | Общий Sonnet user | 1 |
| [interactive-live-regrade-20261024T152425Z-luna-6 / daily-breakdown__giVzSJj](runs/interactive-live-regrade-20261024T152425Z-luna-6/daily-breakdown__giVzSJj) | Luna regrade | 1 |
| [interactive-live-regrade-20261024T152425Z-luna-6-regraded / daily-breakdown-luna-after](runs/interactive-live-regrade-20261024T152425Z-luna-6-regraded/daily-breakdown-luna-after) | Luna regrade | 0 |
| [presentation-e2e-20261025T125809Z / daily-breakdown-after](runs/presentation-e2e-20261025T125809Z/daily-breakdown-after) | Luna regrade | 0 |
| [presentation-e2e-20261025T125809Z / daily-breakdown-before](runs/presentation-e2e-20261025T125809Z/daily-breakdown-before) | Luna regrade | 1 |

Каждый trial содержит `result.json`, verifier reports и reward. У model trials
есть диалог и trace; `artifacts/repo/` содержит сохранённое приложение без Git history.

- [Сравнение четырёх coding agents](SONNET_USER_COMPARISON.md).
- [Исходный Luna trial и новый критерий](LIVE_INTERACTIVE_REGRADE_RESULTS.md).
- [Сохранённая репетиция](DEMO_E2E_RESULTS.md).
- [Сценарий выступления](DEMO.md).
- [Manifest и контрольные суммы](runs/public-manifest.json).

Oracle: 3/3; nop: 0/3; hard-coded control: 0. Сравнительная серия: 12/12 PASS.
Три regrade результата включают исторический FAIL и пару BEFORE/AFTER (1 → 0).
Во всех 23 trials отсутствуют infrastructure exceptions.
