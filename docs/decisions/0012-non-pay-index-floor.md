# 0012. A floor for the non-pay index

Date: 22/12/2026. Status: accepted. Amends [ADR 0006](0006-spike-test-pay-control-and-scope.md) §1 and §4. Decided in stage 1, chunk 6, **before any spike test result was computed**.

## Context
ADR 0006 nulls a department-year's pay index when its pay base is too small to divide by, but sets no such rule for the non-pay index. Non-pay is RDEL minus pay with income rows kept in, so its April–February base is a net figure and can be small or negative. Checked on the first-reported (R12) April–February run rates of the named 10 in the gate years, without looking at March:

- **DfT 2019-20:** the non-pay base is £25m a month, 11.5% of DfT's RDEL run rate, against 58–66% in its other gate years. That's the year Network Rail enters DfT's controllable RDEL slice, with £127m a month of pay and −£88m a month of non-pay (its income exceeds its non-pay costs).
- **Cabinet Office 2024-25 and 2025-26:** the non-pay base is negative (−£14m a month). A ratio with a negative denominator has no meaning. 2022-23 is 8.2%.
- Every other named department-year has a non-pay base of at least 20% of RDEL.

DfT's 2019-20 first-reported non-pay index (38.7) was already known from chunk 3, before this decision. No other non-pay index and no gate result had been looked at.

## Options considered
- **A. Mirror the pay rule** (chosen), with a robustness check without DfT 2019-20.
- **B. Mirror the pay rule with a 20% share floor.** Also drops DfT 2019-20 and Cabinet Office 2022-23, but the 20% would be chosen after seeing where DfT falls.
- **C. No floor.** Relies on pooling and the placebo ranking, but negative bases would flip signs inside a pooled index.

## Decision
1. A department-year's **non-pay index (K32, K32b) is null** when its non-pay run rate is ≤ 0 or below the larger of £2m a month and 5% of its RDEL run rate, the same thresholds as the pay index. The first-reported and final variants are tested separately, each on its own run rate.
2. A null non-pay index makes K33 null and takes the department-year out of the gate population, as a null pay index does.
3. **Robustness, reported with the result:** the outcome (K36) is also computed without DfT 2019-20, Network Rail's first year in the slice. If it changes, the finding says the result isn't robust and shows both, as for DHSC and DfE.

## Consequences
- On the R12 run rates, the rule drops Cabinet Office 2024-25 and 2025-26 from the gate. Cabinet Office keeps five gate years, so it still has a valid result. DfT 2019-20 stays in.
- The floor uses thresholds already set in ADR 0006, so no number was chosen after seeing the data.
- The base is net of income. A department whose income grows faster than its non-pay spend can lose gate years under this rule; the data quality page lists every department-year dropped and why.
