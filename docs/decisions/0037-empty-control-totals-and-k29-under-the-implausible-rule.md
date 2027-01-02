# 0037. An empty control total is tested as zero, outturn is never compared, and K29 follows the implausible-return rule

Date: 01/01/2027. Status: accepted. Amends [ADR 0022](0022-implausible-forecast-returns.md) (how the rule finds a return's total, and its scope) and [ADR 0025](0025-late-spend-up-revisions-and-wording-rule.md) (when K29 is null). Decided in the Phase 3 code review, findings 1.1 to 1.3 in [phase-3-code-review.md](../reviews/phase-3-code-review.md).

## Context
The code review found three gaps between ADRs 0022 and 0025 as written and the models as built.

1. **An empty control total was never tested.** The rule only totalled the (return, control total) pairs that had rows. A return that survives the missing-return rule, because the group filed rows elsewhere, can still have no rows at all for RDEL or CDEL. `mart_forecast_accuracy` counts that as a £0 forecast, so K14 was £0, K15 was −100% and K17 was the whole plan, and the rule never saw it. ADR 0022 already nulls the MOD's 2021-22 R2 RDEL as a partial return: that return has 34 rows and none of them are capital, so its CDEL was measured at −100% (K17 £14,340m) in the named 10.
2. **Outturn could be a neighbour.** The totals included R13, so where the later returns were null or had no rows for the control total (usually R11, when R12 was null), a forecast was compared with the final outturn: 91 return and control total pairs. ADR 0022 chose not to compare with outturn, because that uses hindsight. It changed no flag in the November 2026 data.
3. **K29 ignored the rule.** ADR 0025 says K29 is null when the first-reporting return is nulled, but `mart_revisions` checked only the missing-return rule. Eight K29 rows were first reported in a return ADR 0022 nulls. The MOD's 2021-22 RDEL month 2 was first reported as £20.4m against a final £3,056.7m, a revision of 0.99, and NCA's 2021-22 R1 gave revisions of −999 (RDEL) and +998 (CDEL).

## Options considered
For the empty control total:
- **Test it as zero** (chosen). Zero is what K14 already counts it as, so the rule judges the figure that would be published. A one-return gap between two large totals is flagged, as a spike is. A small body that forecasts no capital in every return stays at zero, because zero against zero is in band and it's under the £100m floor.
- **Null every empty control total.** Simpler, but it throws away the real zeros: bodies with no capital budget would lose every CDEL return, not just the broken ones.
- **Leave it.** K16 keeps three −100% errors that are data-entry gaps, not forecasts.

For the other two there's no real alternative: the code should do what ADRs 0022 and 0025 already say.

## Decision
1. `int_oscar_return_implausible` totals every control total the group reported in any return that year, for every surviving return, with a return that has no rows for it counted as zero.
2. Only in-year returns (R0 to R12) are totalled, so the final outturn (R13) is never one of the returns compared.
3. K29 is null when its first-reporting return is null for that control total under either rule: missing (ADR 0005 rule 3) or implausible (ADR 0022). ADR 0022's scope becomes K14 to K18 and K29.

## Consequences
- 17 department × return × control total combinations are null in the November 2026 data, not 13. The four new ones are all gaps that counted as £0: MOD 2021-22 R2 (CDEL), DCMS 2021-22 R1 (RDEL and CDEL) and the House of Commons Administration 2018-19 R8 (CDEL, not an included group). No return that was flagged before is cleared.
- K16 moves only in the seven pools that hold them. The named 10's CDEL at 10 months goes from 83 department-years, bias +4.4% and MAPE 19.1% to 82, +5.6% and 18.1%. For all included groups, CDEL at 10 months goes from 138, +6.3%, 19.9% to 137, +7.0%, 19.4%; CDEL at 11 months from 123, +3.8%, 19.4% to 122, +4.6%, 18.7%; RDEL at 11 months from 173, +3.3%, 15.4% to 172, +3.9%, 14.9%. The 0- and 12-month figures ADR 0024 quotes don't change.
- 12 K29 rows become null: the eight in returns already flagged, and the four new ones.
- The wording rule (ADR 0025), the phasing marts and the spike test don't change.
- The dbt unit tests cover a one-return gap in capital, a year whose R12 is nulled (so R11 is compared with R10 and R9, not R13) and a K29 month first reported in an implausible return. Undoing any one of the three changes fails its test.
