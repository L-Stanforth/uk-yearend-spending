# 0023. Budget against outturn: the K09 benchmark and net carry-forward

Date: 27/12/2026. Status: accepted (benchmark approach chosen by me on 27/12/2026, before any K11 to K13 result). Builds K09 to K13 (doc 03 Q2) and amends doc 03's K13 wording. Decided in stage 2, chunk 3.

## Context
K09 is the OSCAR I plan as at Supplementary Estimates (ADR 0021). Nothing checked that figure against what HM Treasury published, and OSCAR's plans have gaps a sum can't show: the selected extracts (November 2021 and 2022, after the FCDO merger) keep FCO's plans under FCO but move its R13 outturn into FCDO through Period 0 (2018-19: −£2.23bn on FCO, +£2.24bn on FCDO), so FCDO looks 24% to 29% overspent and FCO fully underspent in 2016-17 to 2019-20. K24 checks outturn against PESA. K09 needed the same kind of check.

K13 also needed a reading of the Budget Exchange rules. Doc 03 defined the carry-forward taken as −Σ `TYPE_BUDEX`, but the plan records hold two things: last year's surrender drawn down (dated before 1 April) and this year's surrender (dated in the year, negative). The Consolidated Budgeting Guidance nets the first off the allowance for the second (§2.9).

## Options considered
For checking K09:
- **Benchmark against the published Supplementary Estimates limits** (chosen). They're the plan at the same date, published by the same body, so a miss means OSCAR's plan for that department-year can't be trusted.
- **Check plan against outturn only.** Circular: a large underspend is what K11 measures, so it can't also be the test of the plan.
- **No check.** FCDO's false underspend would have gone into the finding.

For K13's use of limit:
- **Net carry-forward over the limit** (chosen). It's what the limit caps under §2.9, and it's doc 03's −Σ `TYPE_BUDEX`.
- **Gross surrender over the limit.** It double counts a department that re-surrenders last year's carry-forward. DLUHC's 2016-17 capital surrender of £354m is 4.5 times its limit gross, but £79m net against a £78m limit.

## Decision
1. `estimates_limits` holds each named department's final limits from the year's Supplementary Estimates, citing the table and page or sheet row of every figure: RDEL including depreciation in every year (2016-17 to 2018-19 from the PDF's Tables 3 and 5; 2019-20 from the summary tables workbook), RDEL excluding depreciation from 2020-21, and CDEL.
2. `mart_budget_benchmark` compares each with the OSCAR plan on the same measure, within ±1% or £50m as K24 uses. A control total passes only if every measure published for it passes. `fct_budget_annual` keeps the depreciation ringfence as a flag so the RDEL-including-depreciation years can be compared.
3. Where a named department's control total misses, `mart_budget_outturn` sets `plan_check = outside` and nulls K11 to K13. Plan and outturn stay. `assert_k09_within_estimates_tolerance` lists the misses, severity warn. Groups outside the named 10 are `not_checked`.
4. `budget_group_map` moves FCO's plans into FCDO (DID030) for 2016-17 to 2021-22, so plan meets outturn.
5. DEL rows coded neither RESOURCE nor CAPITAL leave K09 and K10, as published control totals leave them out (ADR 0015). Without this, Home Office 2021-22 RDEL misses by 3%.
6. K12 rates come from each year's Consolidated Budgeting Guidance (`budget_exchange_rates`, the same in every plan year) by the group's Budget Exchange group. K13 reports the surrender, the amount brought in and the net, with use of limit = net / K12. Use of limit above 1 is reported, not capped: approval up to the limit is automatic and HM Treasury can agree more (§2.6).

## Consequences
- 131 of 140 published figures match. Seven department-year control totals are outside and have null K11 to K13: Home Office 2018-19 RDEL (−1.8%) and CDEL (+20%), 2020-21 RDEL (−3.2% excluding depreciation) and CDEL (−5.7%), and 2021-22 RDEL (−3.1%); MoD 2017-18 RDEL (−1.1%) and CDEL (−2.0%). I haven't traced the Home Office gaps. Its Estimate and its OSCAR group may not cover the same bodies.
- An independent recompute of DfT and MoJ from bronze (plan, outturn, surrender and drawdown, all six years, both control totals) matches the mart to the pound.
- Use of limit is above 1 for some large carry-forwards, such as BEIS 2017-18 RDEL and several departments' 2021-22 capital. They read as Treasury-agreed exceptions, not data errors.
- K09 uses the plan RDEL excluding depreciation, but the guidance sets the limit on Resource DEL in the year and lets a department split it between depreciation and the rest (§2.8). K12 is therefore a little low for departments with large depreciation.
- Open: DLUHC 2019-20 RDEL. The plan (£8.0bn) matches its published Estimate, but outturn is £11.35bn in both OSCAR I extracts. It carries a −£2.37bn budget cover transfer with no matching positive leg. One-sided transfers of £2bn to £3bn a year net out of the 2016-17 to 2019-20 plans. DLUHC isn't in the named 10, so it isn't benchmarked, and it's in the included-group totals.
- A dbt unit test covers K11 to K13, the outside null and a zero plan. Mutating use of limit to the gross surrender, or dropping the outside null, fails it.
