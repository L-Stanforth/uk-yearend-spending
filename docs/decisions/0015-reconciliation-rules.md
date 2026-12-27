# 0015. How K24 reconciles with published outturn, and the income-rows sensitivity

Date: 26/12/2026. Status: accepted. Amends [ADR 0005](0005-design-corrections-from-phase-1-review.md) rules 4 and 6 for K24 only, and adds a sensitivity to the spike test ([ADR 0006](0006-spike-test-pay-control-and-scope.md) §4). Decided in stage 1, chunk 7, **after the spike test gate result** ([ADR 0013](0013-spike-test-gate-result.md)), so it adds a sensitivity and changes nothing in the gate.

## Context
K24 compares latest-release OSCAR outturn (the November 2026 OSCAR II annual files, 2021-22 to 2025-26) with HM Treasury's published outturn by department: Public Spending Statistics November 2026 as the headline target, PESA 2026 (July) alongside. The first build showed four places where our rules and the published figures part:

1. **DEL income rows coded neither resource nor capital.** ADR 0005 rule 6 counts them in RDEL "as control totals do". The published outturn doesn't. For the Home Office they're visa income: −£2.0bn, −£3.9bn, −£4.8bn and −£5.3bn in 2022-23 to 2025-26. Without them the Home Office matches to within £0.5m on both totals in every year; with them it's £2bn to £5bn short.
2. **Status.** ADR 0005 rule 4 keeps Submitted rows when a key has no Confirmed or Locked row. The published outturn leaves them out: with the fallback, Wales 2025-26 breaches (+£281m RDEL, +£94m CDEL) and Transport CDEL 2025-26 is −£210m; counting only Confirmed and Locked rows brings both to within £1.5m. The annual files also have a status we hadn't seen, `Closed` (11 rows, each with a Confirmed row for the same key).
3. **DHSC 2021-22 and 2022-23.** RDEL is £2,640m and £3,289m above the published figure. The gaps equal DHSC's non-ringfenced depreciation (P4) to within £0.1m, and DHSC has no P4 in later years. Taking P4 out for every department would break Education and Small and Independent Bodies, so the published figures seem to treat DHSC alone differently in those years.
4. **Scotland 2024-25.** The annual file holds only Scotland's `TYPE_BRC` rows, so its outturn is missing at source.

## Options considered
For the income rows in controllable spend (the owner's call):
- **A. Keep them in controllable spend, and report the spike test without them as a sensitivity** (chosen).
- **B. Take them out of controllable spend everywhere,** matching the published definition. This would change the Home Office's gate years from 2022-23 after the gate result was approved.

## Decision
1. **Controllable spend keeps the income rows** (ADR 0005 rule 6 stands). **K24 leaves them out,** because it tests our pipeline against the published definition.
2. **Spike test sensitivity `unclassified_income_excluded`:** the test is also reported with these rows taken out of non-pay, next to the other sensitivities. It doesn't change the gate.
3. **K24 counts only Confirmed and Locked rows.** Submitted or Closed rows with no Confirmed or Locked row for their key are left out and shown as `oscar_unconfirmed_gbp`. Controllable spend keeps the ADR 0005 fallback. `Closed` is treated like Submitted.
4. **Known differences** that have been looked at are listed in the seed `k24_known_differences` with an explanation (DHSC 2021-22 and 2022-23 RDEL; Scotland 2024-25 RDEL and CDEL). They stay in `mart_reconciliation` and on the data quality page; the K24 test lists only unexplained breaches.
5. **Layout.** The annual outturn has its own staging model (`stg_oscar_annual`), because it has no months or returns. K24 and K27 have their own marts (`mart_reconciliation`, `mart_parse_rejects`), because a published department can cover several OSCAR groups and one group (MHCLG) splits across two departments, so K24 doesn't fit `mart_data_quality`'s department × FY grain.

## Consequences
- **The sensitivity doesn't change the outcome.** With the income rows out: pooled March excess −0.104 (headline −0.105), 10 valid departments, 6 pass (headline 7), **Bookkeeping**. The Home Office's excess falls from 0.176 to 0.143 and its placebo rank from 10 to 9 of 11, so it no longer passes.
- **K24 against PSS November 2026:** 225 comparisons. 8 of the 10 named departments are within tolerance in every year. 13 breaches are unexplained: Defence (9, short by £0.4bn to £2.0bn on RDEL and £1.2bn to £2.0bn on CDEL) and Scotland 2023-24 and 2025-26 (4). Defence was already named as a first investigation in doc 03.
- **Against PESA July 2026:** the same 13, plus Transport 2025-26 (RDEL −£222m, CDEL +£235m). July's 2025-26 figures were provisional and seem to include rows that November's treat as unconfirmed.
- Controllable spend and K24 now differ by design in two ways (income rows and the status fallback). The data quality page has to say so, or a reader will expect them to agree.
