# 0003. KPI method choices

Date: 21/12/2026. Status: accepted, **C1 superseded by [ADR 0005](0005-design-corrections-from-phase-1-review.md)**: the OSCAR files have no Period 13, so the headline uses final-return months and the sensitivity uses March as first reported. C2, C3 and C4 stand.

## Context
The [KPI definitions](../design/03-kpi-definitions.md) left four method choices open (C1–C4). Each changes a headline number, so they're recorded here.

## Decision

| # | Choice | Decision | Reason |
|---|---|---|---|
| C1 | Period 13 (year-end adjustments) in phasing | Keep it as its own period. The headline March index (K03) excludes it. Show P13 share (K06) alongside, plus a sensitivity line with P13 added to March | P13 aligns the books with the accounts; it isn't purchasing. But a large P13 could hide March activity, so it stays visible |
| C2 | Run-rate statistic (K02) | Mean of April–February for the headline. Median shown as a robustness check | The mean ties directly to the £ March excess (K04). The median guards against one lumpy month |
| C3 | "Actual" for forecast error (K15) | Months 1–12 only | Forecast returns cover months 1–12. Including P13 would count accounting adjustments as forecast error |
| C4 | Reconciliation tolerance (K24) | Within ±1% or £50m, whichever is larger | OSCAR's guide says published figures may not be exactly recreatable. Tighter would be noise; looser would hide mapping errors |

## Consequences
- Every phasing chart offers a "P13 added to March" toggle or note, so a reader can see the sensitivity for themselves.
- Run-rate robustness (mean vs median) is reported in the write-up wherever the two disagree materially.
- The K24 reconciliation runs as a dbt test with severity `warn`. A breach goes into the data and method page; it doesn't fail the build.
