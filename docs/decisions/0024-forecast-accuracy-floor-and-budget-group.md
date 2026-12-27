# 0024. Forecast accuracy: a £100m floor, and K17 at the budget group

Date: 27/12/2026. Status: accepted (floor chosen by me on 27/12/2026). Amends doc 03's K15, K16 and K17 wording. Decided in stage 2, chunk 4.

## Context
K15 divides a return's forecast error by A, the final return's spend over months 1 to 12 (ADR 0003 C3). Twelve per cent of included groups' resource rows have an A of zero or less, which has no meaning as a ratio. Small bodies with a positive A give errors of several hundred per cent. Those swamp K16's mean of ratios: capital MAPE across included groups is 0.53 with no floor and 0.12 with one. The rule was chosen after I had seen these coverage and MAPE figures, but before any finding was written. It changes which department-years count, not which way any result points.

K17 compares the forecast with K09, and K09 merges FCO's plans into FCDO (ADR 0023). The forecasts have to be merged the same way, but FCO stopped filing returns after the merger.

## Options considered
For the floor:
- **A of at least £100m** (chosen). It's the floor ADR 0022 already uses. It keeps every named-10 resource year (206 resource and 139 capital department-years across included groups) and drops seven named-10 capital years: HM Treasury five, Cabinet Office one, DWP one.
- **Mirror the pay rule** (A of at least the larger of £24m and 5% of the group's RDEL, ADR 0012). It keeps more small resource bodies (254) but drops nine named-10 capital years.
- **A above zero only.** It keeps the most (299 and 315), but small bodies drive the capital means.

## Decision
1. K15 is measured only where the forecast isn't null (ADR 0005 rule 3, ADR 0022) and A is at least £100m. Otherwise `is_error_measured` is false and K15 is null. K14 is kept either way.
2. K16 pools measured K15 over included groups only, by control budget and horizon: per group, all included groups and the named 10. It keeps the sums and n so any other pooling can be recomputed.
3. K17 sits on the budget group's row: FCO's forecasts add to FCDO's (`budget_group_map`). A member group that filed no forecast that year is left out. If one that did file has a null return, the budget group's K17 is null for that return. K17 is null where the plan missed its benchmark (ADR 0023). Its forecast is on the control-total definition: resource or capital rows outside the depreciation ringfence, non-cash included, as K09 is.
4. An R12 in arrears keeps the calendar's horizon of 0, so each department-year has one return per horizon.

## Consequences
- An independent Python recompute of K16 from the status-resolved rows, re-implementing the null rule, the implausible rule, the floor and the pooling, matches all 646 funnel points.
- The named 10's bias is near zero at every horizon (resource −3.1% at 12 months out, +0.5% at year end). MAPE falls from 8.9% to 1.0% (resource) and from 18.9% to 1.6% (capital).
- A counts restatements after the year as forecast error. DEC066's 2025-26 R12 resource figure is £1.69bn, but R13 is £0.36bn. K29 measures revisions separately.
- Three one-return spikes of 20% to 30% stay in, because they're far below ADR 0022's 10 times: FCDO 2017-18 R3 resource, Home Office 2019-20 R8 resource (£13.8bn between £11.5bn and £11.2bn) and DfE 2024-25 R10 resource. The Home Office one is the December return, so it reaches K17 at `r_SE`. Mid-year level shifts are also kept as forecast error: BEIS 2016-17 resource falls from about £7bn to £1.5bn at R11, and DfE's rises by £5.3bn there.
- dbt unit tests cover K14, K15 and K17 and the funnel. Dropping the floor, counting a member that filed nothing, letting non-cash spend into K14 or ignoring a member's null return each fails them.
