# 0022. Implausible forecast returns are null

Date: 27/12/2026. Status: accepted (approved by me on 27/12/2026, before any forecast accuracy result). Amends the missing-return rule (ADR 0005 rule 3) for K14 to K18. Decided in stage 2, chunk 2. **Amended by [ADR 0037](0037-empty-control-totals-and-k29-under-the-implausible-rule.md)**: a return with no rows for a control total is tested as zero, the final outturn is never one of the returns compared, and K29 follows the rule too (17 flagged, not 13).

## Context
The missing-return rule nulls a department's return when it's missing, all zero or entirely Locked. Some returns pass that rule but can't be forecasts. DFID's 2020-21 R0 forecasts £7,548bn of resource spending, with £7.6bn either side of it. The National Crime Agency's 2021-22 R1 forecasts £489bn, against £0.5bn. Both look like figures entered in pounds instead of thousands. Others are partial: the MOD's 2021-22 R2 forecasts £0.25bn, against £41bn the month after. One such return would swamp pooled forecast error (K15, K16) for its year.

## Options considered
- **Compare each return with its neighbouring returns** (chosen). A data-entry error is a one-return jump that goes back the next month. A real forecast changes and stays changed.
- **Compare each return with the outturn.** Simpler, but it uses hindsight. It would remove the worst forecast errors, which is what K14 to K17 measure, and make forecasting look better than it was.
- **No rule.** Pooled forecast error for 2020-21 and 2021-22 would measure two typing errors.

## Decision
A forecast return (R0 to R11) is null for one department and control total (RDEL or CDEL) when:

1. its full-year total (months 1 to 12) is more than 10 times, or under a tenth of, both returns it's compared with: the previous and next returns that survive the missing-return rule, or, at either end of the year, the two nearest on the side that exists (so a spike in R1 doesn't also flag R0); and
2. at least one of the totals compared is £100m or more, so small bodies' swings aren't flagged.

The rule runs in `int_oscar_return_implausible`. Its thresholds were set from the returns' own totals, before any forecast accuracy figure was computed. At 5 times or 3 times the rule flags one more return (BEIS 2022-23 R1, 5.9 times), so the threshold isn't doing the work.

## Consequences
- 13 department × return × control total combinations are null in the November 2026 data: DFID 2020-21 R0 (RDEL and CDEL), DCMS 2020-21 R3 (both), NCA 2021-22 R1 (both), MOD 2021-22 R2 (RDEL), Government Legal Department 2022-23 R10 (RDEL), Home Office 2024-25 R0 (both, a blank forecast), DfT 2024-25 R1 (both) and ONS 2019-20 R9 (RDEL). They're listed on the data and method page.
- A sustained miss stays in. HM Treasury's 2024-25 capital forecast sat near £17m for six returns against £765m outturn. That's a forecast error, not a data error.
- Two broken returns in a row would compare with each other, and neither would be flagged. It happens once among the included groups: HM Land Registry's 2021-22 R1 and R2 have no capital rows, so both count as £0 (£132.7m from R3) and stay in K16 at −100% ([ADR 0037](0037-empty-control-totals-and-k29-under-the-implausible-rule.md)).
- A dbt unit test covers a spike, a spike's ends, a sustained miss, the £100m floor, a nulled neighbour and R12.
