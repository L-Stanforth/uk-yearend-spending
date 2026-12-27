# 0009. Payments out of provisions leave controllable spend

Date: 22/12/2026. Status: accepted. Amends [ADR 0008](0008-non-cash-exclusions.md) and the controllable spend definition in the [KPI definitions](../design/03-kpi-definitions.md). Decided in stage 1, chunk 3, before the spike test was run.

## Context
OSCAR has 25 accounts named "AI - UTILISATION OF PROVISIONS" that sit in ordinary economic groups: goods and services, grants, staff costs, pensions. They record cash paid out of a provision that was set up earlier. In 2019-20:

- For the included groups, they were £6.3bn of final RDEL non-pay spend: 3.6% of the year, but 8.75% of final March.
- Most of the March amount arrives as year-end revisions: £1,766m in final March against £657m first-reported.
- Each group's DEL utilisation is matched one for one over the year by an equal release of provision in AME (DHSC £3,336m against −£3,336m; DfT, MoD, HMRC and others also match exactly). That looks like HM Treasury's budgeting switch, where the provision is taken up in AME and the cash scores in DEL when it's paid. This is inferred from the matching, not yet checked against the Consolidated Budgeting Guidance.

ADR 0008 removed accounting entries with no purchasing behind them. These rows are real cash, but the spending decision was made when the obligation arose, not in March.

**Results seen before deciding.** The 2019-20 first look had already been computed. Excluding these accounts lowers the non-pay-specific excess, or leaves it unchanged, for every named department (first-reported: MoD 0.69 → 0.61, MoJ 0.21 → 0.18, HMRC −0.19 → −0.47). Choosing to exclude therefore makes a "behaviour" outcome harder to reach, so it can't flatter the headline.

## Options considered
- **A. Keep them**, as DEL control totals count them.
- **B. Exclude them from controllable spend, and report them kept in as a sensitivity** (chosen).

## Decision
A new `is_provision_utilisation` flag in the `account_flags` seed marks any account whose name contains "UTILISATION OF PROVISIONS" (25 accounts in 2019-20: 3 pay, 1 already non-cash). Controllable spend excludes them, so they drop out of K01–K06, the pay and non-pay slices (K31–K33) and comparable accruals. The spike test (K36) is also reported with them kept in, as a sensitivity alongside ADR 0006's robustness variants. The sensitivity changes no gate rule or threshold.

## Consequences
- Controllable spend no longer equals DEL as control totals count it. K24 reconciles control totals (RDEL excluding depreciation, and CDEL), not controllable spend, so it's unaffected.
- `mart_spike_test` (chunk 6) needs a variant with utilisation kept in, so the monthly model has to keep utilisation separable at that point, as it must for the pay excluding ESA-P2 variant.
- Comparable accruals (K28, K30) exclude them too. Payments out of provisions probably do appear in the £25k cash files, so stage 3 should check the cash vs accruals comparison for this.
- The AME-DEL switch reading should be checked against the Consolidated Budgeting Guidance before the write-up.
