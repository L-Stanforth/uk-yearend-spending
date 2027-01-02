# 0025. Late spend-up, revisions and the wording rule result

Date: 27/12/2026. Status: accepted (wording rule result approved by me on 27/12/2026). Builds K18 and K29 and runs the K36 wording rule (ADR 0006 section 4) once. Decided in stage 2, chunk 5. **K29 amended by [ADR 0037](0037-empty-control-totals-and-k29-under-the-implausible-rule.md)**: it's also null when the first-reporting return is implausible (ADR 0022).

## Context
ADR 0013 found Bookkeeping, not robust, for the spike test, and held back any "behaviour" wording until the wording rule was evaluated. The rule needs K17 at the December return against K12, which stage 2 built in chunks 3 and 4. K18 (late spend-up) and K29 (revisions) are context for the forecast questions.

## Decision
1. **K18** sits on `mart_phasing`'s all rows: R13's months 1 to 12 against the December forecast, both from `mart_forecast_accuracy` under its null rules. It's null when the December forecast is null or ≤ 0. It compares returns only, never the annual outturn files (V7). It has a MetricFlow ratio metric.
2. **K29** has its own mart (`mart_revisions`) at group × FY × control budget × month. A month is first reported in the earliest return whose release-calendar months of outturn include it. K29 is null when that return is nulled or the department-year is in arrears, because a department a month behind reports each month's actual one return later.
3. **The wording rule** runs in `mart_wording_rule` over `int_wording_rule_department_year`:
   - **Population:** the spike test's gate department-years (headline variant) in plan years 2016-17 to 2019-20.
   - **Split:** K17 at R8 on RDEL above K12, against at or below it. A department-year with no comparison is left out: a plan outside its benchmark (MoD 2017-18, Home Office 2018-19) or a null December return.
   - **Measure:** each side's excess is pooled as the spike test pools it: summed non-pay March over summed non-pay run rate, less the same for pay.
   - **COVID sensitivity:** adds 2020-21 and 2021-22 where they pass the gate's other checks.
   - **Thresholds:** unchanged from ADR 0006: a gap of at least 0.10, with at least 8 department-years on each side.
4. K17 against K12 is in the department-year model, not `mart_budget_outturn` as doc 04 planned, because `mart_forecast_accuracy` already reads that mart.

## Result (November 2026 data)
| Variant | Above limit | At or below | Excess above | Excess at or below | Gap | Wording |
|---|---|---|---|---|---|---|
| Headline, 2016-17 to 2019-20 | 10 | 26 | 0.171 | 0.280 | −0.109 | not linked to the carry-forward position |
| With COVID years, to 2021-22 | 17 | 37 | 0.123 | 0.374 | −0.252 | not linked to the carry-forward position |

Department-years expecting an underspend above their limit in December show a smaller first-reported March excess than the rest, not a larger one. The finding describes any non-pay-specific excess as "a non-pay-specific March excess, not linked to the carry-forward position", and never as behaviour.

## Consequences
- The Home Office's 2019-20 December return is a one-return spike (ADR 0024). At its neighbours' level, the Home Office would still be below its limit, so the split doesn't change.
- Both sides show a positive excess in 2016-17 to 2019-20, while the spike test's headline pools all gate years, the OSCAR II years included (−0.105). The wording rule says only how the two sides compare; the spike test outcome (ADR 0013) is unchanged.
- dbt unit tests cover K18, K29 and the wording rule. Mutations of the arrears checks, the plan-year bound, the gap rule and the non-cash filter each fail them.
