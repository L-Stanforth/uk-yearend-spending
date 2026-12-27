# 0005. Design corrections from the Phase 1 review

Date: 21/12/2026. Status: accepted, **rule 3 amended by [ADR 0006](0006-spike-test-pay-control-and-scope.md)** (it applies to in-year returns only; a Locked final return is valid); **rules 4 and 6 amended for K24 only by [ADR 0015](0015-reconciliation-rules.md)** (K24 counts only Confirmed and Locked rows and leaves out DEL income rows coded neither resource nor capital, as published outturn does; controllable spend is unchanged). Amends [ADR 0002](0002-headline-question-sources-and-scope.md) and [ADR 0003](0003-kpi-method-choices.md).

## Context
The [Phase 1 review](../reviews/phase-1-design-review.md) probed the real OSCAR and £25k files and verified 12 findings (V1–V12). Several assumptions in ADRs 0002 and 0003 were wrong about what the files contain. The headline question still holds: the accruals March spike is clearly visible in 2025-26.

## Decision

### Years per question (replaces ADR 0002's single year range)

| Question / metric | Years | Why |
|---|---|---|
| Q1 phasing (accruals) | FY 2016-17 – 2025-26 | Monthly outturn exists in OSCAR I (to 2021-22) and the in-year files (2021-22 on) |
| Q1 cash timing, Q4 March detail | FY 2016-17 – 2025-26 | £25k files |
| Q2 budget vs actual (K09–K13) | **FY 2016-17 – 2021-22**, plus 2022-23 – 2025-26 only if a reliable published table of final plans is found (a hand-built, cited seed of about 80 figures) | Plans are published only in OSCAR I extracts (V1) |
| Q3 forecast accuracy (K14–K16), late spend-up (K18) | Every year with forecast returns: 2016-17 – 2021-22 (OSCAR I) and 2021-22 – 2025-26 (in-year files), confirmed per year in the build | These don't need Plans (V12) |
| Forecast underspend vs plan (K17) | Same years as Q2 | Needs Plans |

### Two scopes (replaces ADR 0002's "core department and executive agencies first")
- **Group scope:** the whole departmental group, ALBs included. Used for budget vs actual, forecasts, headline accruals phasing and reconciliation. This is the level budgets and the carry-forward incentive apply to (V2).
- **Matched scope:** OSCAR organisations whose payments appear in the £25k files. Used only for the cash vs accruals comparison, which also restricts OSCAR to non-pay economic categories so both sides measure similar spending (V3).

### Rules
1. **No Period 13.** The files have none (V6). The headline March index uses the **final return's** months P01–P12. The sensitivity uses March as first reported as outturn, before year-end revisions. This **replaces ADR 0003 C1.** ADR 0003 C3 stands: actual = Σ final-return P01–P12.
2. **Which months are actuals** comes from a **release calendar seed** (return → months of outturn, with per-department arrears overrides), not from the data (V4).
3. **Missing, zero or entirely Locked return** for a department → **null**, never 0 (V4, V5).
4. **Status:** Confirmed or Locked, case-insensitive. Submitted or Draft only where no Confirmed or Locked row exists for the same key (V5).
5. **Release vintage:** budget vs actual uses each year's own first OSCAR I extract (plans and outturn on the same boundaries). Reconciliation (K24) compares latest-release outturn with latest PESA. Late spend-up (K18) compares forecast returns with the final forecast return, never with annual outturn (V7).
6. **DEL income rows** coded neither resource nor capital count towards RDEL, as control totals do. Affected department-years are flagged (V7).
7. **Recipient sector** replaces the yes/no transfer flag: central government, local government and schools, NHS, other public sector, private and third sector, unclassified. Headline cash metrics use **private and third sector** only (V8).
8. **Budget Exchange:** the carry-forward actually taken comes from `TYPE_BUDEX` plan records. The size band comes from HM Treasury's `BX_VALIDATION_GROUP` where published (V9).
9. **March index** is null when March spend ≤ 0 (V10).
10. **Bronze** is defined per source era: OSCAR I pipe text, OSCAR II XLSX, quarterly CSV (V11).

## Consequences
- Budget vs actual pages default to the latest year with Plans (2021-22 unless seeded), not 2025-26. The dashboard says why.
- The cash vs accruals comparison may be "not comparable" for some departments (coverage under 50%). That's a finding to report, not a failure.
- K18 is redefined as **late spend-up** (the change in forecast full-year spend after the December deadline), so it works without Plans in every forecast year. Its link to the March index is partly mechanical: an unforecast March spike raises both. The write-up says so.
- New metrics: K28 cash coverage, K29 revision to reported actuals, K30 comparable accruals March index.
- First build investigations: which forecast returns exist each year; the release calendar; a final-plans source for 2022-23 onwards; the Home Office and MoD reconciliation gaps.
