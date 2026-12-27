# 0013. Spike test gate result

Date: 22/12/2026. Status: accepted. Records the outcome of the decision gate set in [ADR 0006](0006-spike-test-pay-control-and-scope.md) §4, with the floor from [ADR 0012](0012-non-pay-index-floor.md). Built in stage 1, chunk 6.

## Context
ADR 0006 asks whether the March spike in departmental spending is year-end bookkeeping, common to pay and non-pay, or a March excess specific to non-pay. Its thresholds, population, pooling, placebo test and robustness checks were fixed before any result was computed, and the tests for the outcome logic (T4) and the placebo calculation (T7) passed on hand-built data first. The result needs my approval before stage 2.

Data: OSCAR I 2016-17 to 2019-20 and in-year returns for 2022-23, 2024-25 and 2025-26, first-reported values from R12. 2023-24 isn't published by HM Treasury at the time of writing, so the gate has seven years.

## Result

| Variant | Pooled excess (X0_all) | Valid departments | Passing | Outcome (K36) |
|---|---|---|---|---|
| **Headline** | **−0.105** | 10 | 7 | **Bookkeeping** |
| Without DHSC and DfE | 0.380 | 8 | 7 | Non-pay-specific March excess |
| Without DfT 2019-20 | −0.113 | 10 | 6 | Bookkeeping |
| Final return | −0.155 | 10 | 6 | Bookkeeping |
| Pay excluding ESA-P2 | −0.106 | 10 | 7 | Bookkeeping |
| Utilisation of provisions kept in | −0.097 | 10 | 6 | Bookkeeping |

Headline, by department: Cabinet Office, DfT, DWP, HMRC, Home Office, MoD and MoJ pass (a positive excess that beats at least 10 of their 11 placebo months). DHSC (X0 −0.163) and DfE (−0.424) have negative excesses; HMT beats 8 of 11.

## Decision
The gate outcome is **Bookkeeping, not robust**. Under ADR 0006, because the outcome changes without DHSC and DfE, the finding says so and shows both readings:
- **weighted by money**, the March spike is common to pay and non-pay, so it's mostly year-end accounting;
- **department by department**, 7 of 10 named departments show a non-pay-specific March excess.

The "behaviour" wording rule (ADR 0006 §4) isn't evaluated yet; until it is, no excess is described as behaviour. (Evaluated in [ADR 0025](0025-late-spend-up-revisions-and-wording-rule.md): not linked to the carry-forward position.) Stage 2 goes ahead as planned.

## Why the readings differ
The pooled excess is a ratio of sums across departments, so it weights by size. DHSC and DfE are 78.5% of the pooled non-pay base and 77.3% of the pay base, so X0_all is in effect their result. They are also the two departments whose pay may exclude NHS trusts and academies, which is why their exclusion was a robustness check. How strongly they dominate the pooled measure wasn't worked out at design time; it's stated here rather than corrected after the fact.

## Interpretations made before results
The build recorded its readings of the ADRs before computing anything. The one that matters: an index that is null under doc 03's existing rule for K03 (null when March ≤ 0) takes the department-year out of the gate, like any other null index. That drops Cabinet Office 2018-19 (non-pay March −£12m) and **MoD 2025-26, whose first-reported non-pay March is −£40.6bn** on a £5.4bn run rate (its final March is +£2.1bn, and its 2024-25 run rate was £1.5bn). I read that as an anomaly in the R12 return rather than spending. Kept in, it alone would turn both the headline and the without-DHSC-and-DfE variant into clear Bookkeeping. It's listed on the data quality page.

## Consequences
- The written finding leads with the split result, not a single label, and names DHSC and DfE as the reason.
- The result was computed and checked twice: by the dbt marts, and by an independent exact-fraction recompute of every variant from `int_spike_test_department_year`.
- When 2023-24 is published, the gate is rerun on eight years and the result recorded against the data release tag (ADR 0007). The thresholds don't change.
