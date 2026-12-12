# Archived results

> This catalog covers the previous export. For the current selection across Harbor and MLflow,
> including the native reviews, see the [demo guide](DEMO.md).

This public selection contains **10 jobs and 23 trials**. It includes both passing and failing
controls from the original experiments.

| Job / trial | Purpose | Reward |
|---|---|---:|
| [gate-20261024T151241Z-oracle / daily-breakdown__2mg5mn7](runs/gate-20261024T151241Z-oracle/daily-breakdown__2mg5mn7) | Control | 1 |
| [gate-20261024T151241Z-oracle / missing-refunds__fuoX8Ux](runs/gate-20261024T151241Z-oracle/missing-refunds__fuoX8Ux) | Control | 1 |
| [gate-20261024T151241Z-oracle / partial-refund__HVxu8Z3](runs/gate-20261024T151241Z-oracle/partial-refund__HVxu8Z3) | Control | 1 |
| [gate-20261024T151241Z-nop / daily-breakdown__V8qMFsb](runs/gate-20261024T151241Z-nop/daily-breakdown__V8qMFsb) | Control | 0 |
| [gate-20261024T151241Z-nop / missing-refunds__kT5bchS](runs/gate-20261024T151241Z-nop/missing-refunds__kT5bchS) | Control | 0 |
| [gate-20261024T151241Z-nop / partial-refund__DcDLB2K](runs/gate-20261024T151241Z-nop/partial-refund__DcDLB2K) | Control | 0 |
| [gate-20261024T151241Z-hardcoded / hardcoded-total__RmN4n7F](runs/gate-20261024T151241Z-hardcoded/hardcoded-total__RmN4n7F) | Control | 0 |
| [interactive-20261025T143326Z-luna-6 / daily-breakdown__hPGjHBG](runs/interactive-20261025T143326Z-luna-6/daily-breakdown__hPGjHBG) | Shared Sonnet user | 1 |
| [interactive-20261025T143326Z-luna-6 / missing-refunds__JeERu2d](runs/interactive-20261025T143326Z-luna-6/missing-refunds__JeERu2d) | Shared Sonnet user | 1 |
| [interactive-20261025T143326Z-luna-6 / partial-refund__Ux8h6kB](runs/interactive-20261025T143326Z-luna-6/partial-refund__Ux8h6kB) | Shared Sonnet user | 1 |
| [interactive-20261025T144215Z-haiku-5.5 / daily-breakdown__xEAHD7f](runs/interactive-20261025T144215Z-haiku-5.5/daily-breakdown__xEAHD7f) | Shared Sonnet user | 1 |
| [interactive-20261025T144215Z-haiku-5.5 / missing-refunds__srdm7Nb](runs/interactive-20261025T144215Z-haiku-5.5/missing-refunds__srdm7Nb) | Shared Sonnet user | 1 |
| [interactive-20261025T144215Z-haiku-5.5 / partial-refund__Xkw4Jtd](runs/interactive-20261025T144215Z-haiku-5.5/partial-refund__Xkw4Jtd) | Shared Sonnet user | 1 |
| [interactive-20261025T144215Z-sonnet-5.5 / daily-breakdown__YT5afN2](runs/interactive-20261025T144215Z-sonnet-5.5/daily-breakdown__YT5afN2) | Shared Sonnet user | 1 |
| [interactive-20261025T144215Z-sonnet-5.5 / missing-refunds__pvGqtKC](runs/interactive-20261025T144215Z-sonnet-5.5/missing-refunds__pvGqtKC) | Shared Sonnet user | 1 |
| [interactive-20261025T144215Z-sonnet-5.5 / partial-refund__Y9dgyoU](runs/interactive-20261025T144215Z-sonnet-5.5/partial-refund__Y9dgyoU) | Shared Sonnet user | 1 |
| [interactive-20261025T144215Z-sol-6.1 / daily-breakdown__CnNoe3R](runs/interactive-20261025T144215Z-sol-6.1/daily-breakdown__CnNoe3R) | Shared Sonnet user | 1 |
| [interactive-20261025T144215Z-sol-6.1 / missing-refunds__yy32btS](runs/interactive-20261025T144215Z-sol-6.1/missing-refunds__yy32btS) | Shared Sonnet user | 1 |
| [interactive-20261025T144215Z-sol-6.1 / partial-refund__ChuGMJB](runs/interactive-20261025T144215Z-sol-6.1/partial-refund__ChuGMJB) | Shared Sonnet user | 1 |
| [interactive-live-regrade-20261024T152425Z-luna-6 / daily-breakdown__giVzSJj](runs/interactive-live-regrade-20261024T152425Z-luna-6/daily-breakdown__giVzSJj) | Luna regrade | 1 |
| [interactive-live-regrade-20261024T152425Z-luna-6-regraded / daily-breakdown-luna-after](runs/interactive-live-regrade-20261024T152425Z-luna-6-regraded/daily-breakdown-luna-after) | Luna regrade | 0 |
| [presentation-e2e-20261025T125809Z / daily-breakdown-after](runs/presentation-e2e-20261025T125809Z/daily-breakdown-after) | Luna regrade | 0 |
| [presentation-e2e-20261025T125809Z / daily-breakdown-before](runs/presentation-e2e-20261025T125809Z/daily-breakdown-before) | Luna regrade | 1 |

Each trial includes `result.json`, verifier reports, and the reward. Model trials also include the
conversation and trace. The `artifacts/repo/` directory holds the saved application without Git
history.

- [Comparison of four coding agents](SONNET_USER_COMPARISON.md)
- [Original Luna trial and the new criterion](LIVE_INTERACTIVE_REGRADE_RESULTS.md)
- [Recorded rehearsal](DEMO_E2E_RESULTS.md)
- [Demo walkthrough](DEMO.md)
- [Manifest and checksums](runs/public-manifest.json)

The oracle passed 3/3 tasks, nop passed 0/3, and the hardcoded control earned 0. All 12 comparison
trials passed. The three regrades include the original failure and the BEFORE/AFTER pair with
rewards of 1 and 0. All 23 trials completed without infrastructure exceptions.
