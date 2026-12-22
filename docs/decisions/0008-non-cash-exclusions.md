# 0008. Which accounting entries leave controllable spend

Date: 22/12/2026. Status: accepted. Amends the controllable spend definition in the [KPI definitions](../design/03-kpi-definitions.md) (from ADR 0002 and ADR 0005). Decided in stage 1, chunk 2, before any stage 1 result was computed.

## Context
Controllable spend (K01–K06, K14–K18, and the pay and non-pay slices in [ADR 0006](0006-spike-test-pay-control-and-scope.md)) excluded "depreciation, impairments and provisions". Building the `account_flags` seed from the 2019-20 OSCAR I extract showed other accounting entries with no purchasing behind them, which the old wording left in non-pay spend:

| Economic group | Name in OSCAR | Accounts (2019-20) |
|---|---|---|
| X1 | Profit/loss on disposal of fixed assets | 3 |
| X2 | Profit/loss on disposal of intangible assets | 1 |
| X4 | Profit/loss on disposal of financial assets | 5 |
| R1 | Loan write-offs (mutual consent) | 5 |
| M2 | ECL loan write-offs (mutual consent) | 4 |
| R2 | Bad debts | 2 |
| F2 | Inventory write-offs | 1 |
| Y1 | Notional items | 13 |

Year-end entries like these land in March without any buying. Left in non-pay spend, they would raise the non-pay March index and could make bookkeeping look like behaviour: the false positive the spike test exists to rule out.

## Options considered
- **A. Keep the narrow wording** (depreciation, impairments, provisions only). Matches the original text, but leaves known non-purchasing entries in the non-pay slice.
- **B. Also exclude disposals, write-offs and notional items** (chosen).
- **C. Exclude everything non-cash-looking, including the Z1–Z4 unallocated reserves.** Z1–Z4 are budget reserves, not accounting entries, so this goes further than the reasoning supports.

## Decision
Controllable spend excludes depreciation, impairments and provisions (economic groups P1–P4, L1, L2, L4, L5, M1, E3) **and** disposals (X1, X2, X4), write-offs and bad debts (R1, M2, R2, F2) and notional items (Y1). The list lives in `scripts/build_seeds.py`, which sets `is_non_cash` in the `account_flags` seed: 103 of 545 accounts in 2019-20. No account is both pay and non-cash. Z1–Z4 stay in.

## Consequences
- The non-pay slice is narrower, which makes a "behaviour" outcome harder to reach, not easier. That's the cautious direction for the headline.
- Test T3 becomes an error: no ESA-P51 rows in the controllable RDEL slice. The 1,450 RDEL rows coded ESA-P51 in 2019-20 are all on two disposal accounts, now non-cash.
- When more years are loaded, new account codes in these groups are picked up automatically, because the rule is by economic group, not by account.
- Still to check in chunk 3: "utilisation of provisions" accounts that sit inside ordinary groups such as staff costs and goods and services.
