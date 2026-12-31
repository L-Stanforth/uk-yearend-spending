# Dashboard wireframes

Phase 1 (design), chunk 5. Drafted 21/12/2026. Serves the [stakeholder brief](02-stakeholder-brief.md) using metrics from the [KPI definitions](03-kpi-definitions.md) and marts from the [data model](04-data-model.md). Revised 21/12/2026 after the [Phase 1 review](../reviews/phase-1-design-review.md) ([ADR 0005](../decisions/0005-design-corrections-from-phase-1-review.md)): no P13 toggle, a cash coverage gate, budget pages limited to plan years, and late spend-up in place of late underspend. **Revised again 21/12/2026 for [ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md)**: the pay control and spike test on pages 2 and 6, all included groups selectable, COVID years marked, and marts by grain.

These are **low-fidelity** layouts: what goes where, which chart form, which metric. **Every number in the sketches (1.4×, 2.1%, 214, etc.) is a made-up placeholder to show layout, not a finding.** Colours are picked and validated in the build phase (a validator script checks colour-blind safety). The layouts mean neither tool's look gets designed twice.

## Design rules for every page

- **One filter row at the top** scopes every chart on the page: Financial year (default: latest complete year), Department (default: the 10 named departments; any included group selectable, 39 in 2019-20), Control budget (RDEL / CDEL / Both). No filters inside chart cards.
- **Emphasis over rainbow.** The selected department is drawn in the accent colour, and the other nine in grey for context. With "All" selected, the government total is the accent. Ten categorical colours would fail colour-blind checks and bury the point. Other included groups are grey too.
- **COVID years marked.** Every chart across years shows 2020-21 and 2021-22 as a hatched band labelled "COVID regime", and headline averages say whether they include them.
- **Every chart has a subtitle stating basis and units**, e.g. "Accruals · £m · DEL excl. non-cash · source: OSCAR".
- **No dual axes.** Cash vs accruals goes on one axis by **indexing both to their own run rate (= 1.0)**.
- **Every chart has a table view** (Evidence `DataTable` underneath), so no value is reachable only by hover or colour.
- **Selective labels.** Label the selected series, the extreme value and the 1.0 baseline. Leave the rest to tooltips and the table.
- **Each page opens with a one-sentence answer**, written from the data at build time. That's the storytelling layer, and why Evidence (Markdown + SQL) suits the public site.

## Page 1. Overview

```
┌──────────────────────────────────────────────────────────────────────────┐
│ [FY 2025-26 ▾] [Department: All ▾] [Budget: Both ▾]                      │
├──────────────────────────────────────────────────────────────────────────┤
│ HERO   "In March 2026, departments spent 1.4× a normal month"            │
│        £X.Xbn above run rate · accruals · 10 departments        (K03/K04)│
├──────────────┬──────────────┬──────────────┬─────────────────────────────┤
│ March index  │ Underspend   │ Forecast     │ March supplier              │
│ 1.42 ▲0.05   │ 2.1% of plan │ error at 6m  │ concentration ΔHHI          │
│              │ FY 2021-22 † │              │                             │
│ ▁▂▃▂▄ (FYs)  │ ▁▂▂▃▂        │ −3.4% bias   │ +180 pts                    │
│ (K03)        │ (K11 %)      │ (K16)        │ (K21)                       │
├──────────────┴──────────────┴──────────┬───┴─────────────────────────────┤
│ March index by year, 2016-17 → 2025-26  │ March index by department, FY  │
│ line; baseline 1.0; selected = accent   │ ranked horizontal bars;        │
│ others grey                             │ 1.0 reference line             │
└─────────────────────────────────────────┴────────────────────────────────┘
│ "What this means" — 3 sentences, plus a link to each question's page     │
```

| Element | Form (and why) | Data |
|---|---|---|
| Hero | **Hero figure**: one number leads the dashboard | `mart_phasing` K03, K04, all departments |
| KPI row | **Stat tiles** with a sparkline across years. One headline per question. † The underspend tile shows the latest year with Plans (2021-22 unless seeded) and says so, because Plans aren't published after it | K03, K11 %, K16 (h = 6), K21 ΔHHI |
| Trend | **Line + emphasis**: change over time, one series is the point | `mart_phasing` by FY |
| By department | **Ranked horizontal bars**, one hue: compare magnitudes, long names | `mart_phasing` for the selected FY |

## Page 2. Phasing: is March above the run rate?

```
┌──────────────────────────────────────────────────────────────────────────┐
│ [FY ▾] [Department ▾] [Budget ▾]   [☐ March as first reported]           │
│ Answer: "<dept>'s March spend was 1.6× its Apr–Feb average…"             │
├──────────────────────────────────────────────────────────────────────────┤
│ Monthly controllable spend, FY · columns Apr … Mar (final return)        │
│ run-rate reference line · March = accent; first-reported March as a tick │
├─────────────────────────────────────┬────────────────────────────────────┤
│ Cash vs accruals, indexed (=1.0)    │ March index heatmap                │
│ x: Apr … Mar, then April (next FY)  │ rows: 10 named depts (default)     │
│ two lines on ONE indexed axis:      │ cols: FY 2016-17 … 2025-26         │
│  comparable accruals (K30), cash    │ diverging, neutral at 1.0          │
│ coverage shown (K28); if < 50%:     │ tooltip: K03, K04, n months        │
│ "not comparable: £25k covers X%"    │ n/a cells hatched + labelled       │
├─────────────────────────────────────┴────────────────────────────────────┤
│ Pay control (RDEL slice): pay vs non-pay March index by FY               │
│ paired dots per FY on one axis: pay (K31), non-pay (K32), gap = K33;     │
│ toggle on → first-reported K31b, K32b, K33b · COVID years hatched        │
│ pay index null → "n/a: pay too small" · arrears years labelled           │
├──────────────────────────────────────────────────────────────────────────┤
│ Table: K03 · K03b · K04 · K05 · K06 · K07 · K08 · K28 · K30 · date basis │
│        K31 · K32 · K33 (+ b) · K06 pay / non-pay · K37 · arrears flag    │
└──────────────────────────────────────────────────────────────────────────┘
```

| Element | Form (and why) | Data |
|---|---|---|
| Monthly profile | **Columns** with a reference line. First-reported March shown as a tick on the March column, so year-end revisions are visible (ADR 0005 rule 1) | `mart_phasing` month columns, K02, K06 |
| Cash vs accruals | **Indexed lines on one axis**: two measures on different scales become comparable without a dual axis. Shown only when 0.5 ≤ K28 ≤ 2.0 ([ADR 0030](../decisions/0030-cash-vs-accruals.md)), otherwise a labelled empty state that says why | `mart_cash_comparison` K30 path (comparable accruals), K07/K08 path (cash), K28 |
| Heatmap | **Diverging heatmap**: above or below a 1.0 baseline is a polarity job. Grid of departments × years | `mart_phasing` K03 |
| First-reported toggle | Checkbox. Switches K03 to K03b and the pay control to K31b–K33b (March before year-end revisions, from R12) | `mart_phasing` K03b, K31b–K33b |
| Pay control | **Paired dots (dumbbell) on one axis**: two indices on the same scale, so the gap reads as a length without a dual axis. Pay can't be rushed, so a gap means non-pay rose beyond the year-end accounting that also hits pay ([ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md)) | `mart_phasing` rows with `cost_type` pay and non-pay: K31, K32, K33 |

## Page 3. Budget vs actual

```
┌──────────────────────────────────────────────────────────────────────────┐
│ [FY ▾ 2016-17 … 2021-22] [Department ▾] [Control total ▾]                │
│ Note: "HM Treasury hasn't published Plans since 2021-22"                 │
│ Answer: "Departments underspent £X.Xbn (2.1%) against final plans…"      │
├──────────────────────────────────────────────────────────────────────────┤
│ Variance bridge: Final plan → each department's under/overspend → Outturn│
│ waterfall; underspends and overspends in the two diverging colours;      │
│ single-department view: Plan → RDEL var. → CDEL var. → Outturn           │
├─────────────────────────────────────┬────────────────────────────────────┤
│ Carry-forward taken vs limit        │ Underspend % by year               │
│ meter list: one row per department, │ line + emphasis, baseline 0%       │
│ bar = carry-forward taken (BX),     │ (selected dept vs grey others)     │
│ marker = limit; underspend before   │                                    │
│ carry-forward as a figure (K13)     │                                    │
├─────────────────────────────────────┴────────────────────────────────────┤
│ Table: K09 · K10 · K11 £ · K11 % · K12 · BX · U_pre · BX/L · BX group    │
└──────────────────────────────────────────────────────────────────────────┘
```

| Element | Form (and why) | Data |
|---|---|---|
| Variance bridge | **Waterfall**: the classic FP&A plan-to-actual bridge, and what finance managers expect to see | `mart_budget_outturn` K09, K10, K11 |
| vs limit | **Meter list**: several ratios, each against its own limit | K12, K13 (BX, U_pre, BX/L) |
| Trend | **Line + emphasis** on a 0% baseline | K11 % by FY |

## Page 4. Forecast accuracy: did forecasts see it coming?

```
┌──────────────────────────────────────────────────────────────────────────┐
│ [FY ▾] [Department ▾] [Budget ▾]     n = years with returns (shown)      │
│ Answer: "Six months out, forecasts under-forecast spending by 3.4%…"     │
├─────────────────────────────────────┬────────────────────────────────────┤
│ Forecast funnel                     │ Forecast path, selected dept & FY  │
│ x: months before year end (10 → 0)  │ x: forecast return (Jun → Mar)     │
│ y: forecast error %, baseline 0     │ y: forecast full-year outturn £m   │
│ bias line + MAPE line; selected     │ reference lines: final plan (plan  │
│ dept accent, all-depts grey         │ years only), final return · Supps  │
│ points labelled with n years        │ marked as a vertical rule          │
├─────────────────────────────────────┴────────────────────────────────────┤
│ Was the March spike foreseen at the December deadline?                   │
│ scatter: x = late spend-up % (K18), y = March index (K03)                │
│ one dot per dept × FY · selected dept accent · fitted line + r, n shown  │
│ plan years: dots shaped by expected underspend above/below limit (K17)   │
│ caption: "partly linked by construction; association, not cause"         │
└──────────────────────────────────────────────────────────────────────────┘
```

| Element | Form (and why) | Data |
|---|---|---|
| Funnel | **Lines on a 0 baseline**: bias and accuracy by horizon | `mart_forecast_funnel` K16 |
| Forecast path | **Line with reference lines**: shows the expected underspend closing (or not) against plan, with the December deadline marked | `mart_forecast_accuracy` K14, K17; K09, K10 |
| Linking scatter | **Scatter with emphasis**: links Q1 and Q3. Single colour plus highlight, because all-pairs forms cap at 3 categories. Shape (not colour) carries the above/below-limit split, so identity is never colour alone | `mart_phasing` K18 vs K03; `mart_budget_outturn` K17 at `r_SE` vs K12 |

## Page 5. What gets bought in March

```
┌──────────────────────────────────────────────────────────────────────────┐
│ [FY ▾] [Department ▾] Cash basis · £25k payments · private & third sector│
│ Answer: "IT and construction made up 60% of the March excess…"           │
├─────────────────────────────────────┬────────────────────────────────────┤
│ Contribution to March excess        │ Category share: Apr–Feb → March    │
│ diverging horizontal bars, ranked   │ dumbbell per category              │
│ (categories that fell in March      │ (before → after, 2 shades)         │
│  go left of zero)                   │                                    │
├──────────────┬──────────────┬───────┴────────────────────────────────────┤
│ Payments ≥£1m│ Transfers by │ Supplier concentration: Apr–Feb → March    │
│ March vs avg │ sector:      │ dumbbell per department (HHI), with the    │
│ 214 vs 120   │ March index  │ classification coverage per row (K25)      │
│ (K22)        │ (K19)        │                                            │
├──────────────┴──────────────┴────────────────────────────────────────────┤
│ Categories: March £ · Apr–Feb avg · March index · contribution ·         │
│ payments ≥£1m (no supplier names, ADR 0031)                              │
└──────────────────────────────────────────────────────────────────────────┘
```

| Element | Form (and why) | Data |
|---|---|---|
| Contribution | **Diverging ranked bars**: some categories fall in March, so polarity matters | `mart_march_detail` K20 |
| Share shift | **Dumbbell**: before → after per item | `mart_march_detail` |
| HHI | **Dumbbell** per department, with coverage alongside so a reader can judge it | `mart_concentration` K21, K25 |
| Stat tiles | Single numbers with a comparison | K22; `mart_transfers` by recipient sector (K19) |
| Category table | **Table**: more than 7 items, and exact values matter. No supplier names: ADR 0007 keeps supplier-level data out of every release ([ADR 0031](../decisions/0031-what-gets-bought-in-march.md)) | `mart_march_detail` K20, K22 |

## Page 6. Data and method

```
┌──────────────────────────────────────────────────────────────────────────┐
│ Coverage: £25k files by department × month (2016-17 → 2025-26)           │
│ grid; status = parsed ✓ · missing ✕ · PDF gap ◐ (icon + label, not       │
│ colour alone)                                                    (K23)   │
├─────────────────────────────────────┬────────────────────────────────────┤
│ Reconciliation to published outturn │ Data quality meters                │
│ table: dept · FY · ours · published │ supplier matching coverage (K25)   │
│ · diff % · ✓/⚠ (±1% or £50m)  (K24) │ top-50 review (K26) · rejects (K27)│
│ latest release vs latest PESA       │ null returns · status fallbacks ·  │
│                                     │ pay vs accounts (K35) · arrears    │
├─────────────────────────────────────┴────────────────────────────────────┤
│ Spike test: behaviour or bookkeeping?                       (K36, K34)   │
│ outcome per variant: headline · without DHSC & DfE · final return ·      │
│ pay excl. bought-in staff · icon + label, thresholds stated beside it    │
│ strip per department: March excess vs its 11 placebo months, pass ✓/✕    │
├──────────────────────────────────────────────────────────────────────────┤
│ Method notes: cash vs accruals · scopes · coverage gate · year-end       │
│ revisions · plan years · release vintage · date bases · pay control ·    │
│ Period 0 era break · included groups · COVID regime · data release tag   │
│ · known gaps · links to the KPI definitions · sources · OGL attribution  │
└──────────────────────────────────────────────────────────────────────────┘
```

Status colours appear **only** here, always with an icon and label. Elsewhere, colour means identity or polarity, never good or bad.

## As built in stage 1 (chunk 9)

Pages 2 and 6 are built in `site/` (Legacy Evidence, [ADR 0018](../decisions/0018-legacy-evidence-for-the-public-site.md)) from the stage 1 marts. Where the build differs from the sketches above:

- Everything from the £25k files (cash vs accruals on page 2, K23 coverage and K25/K26 on page 6, K07, K08, K28 and K30 in the table) shows a labelled "not built yet" note until stage 3.
- The budget filter offers RDEL and CDEL only. There's no RDEL plus CDEL row in `mart_phasing`, and adding them up on the page would put metric logic in the site.
- The department filter opens on one department (DfT); the heatmap already shows all 10.
- The pay control is two dots per year without a connecting line, and the COVID years are a shaded band rather than hatching (the heatmap's table carries the COVID flag).
- Year labels on the heatmap and pay chart are shortened (`19-20`) so every year fits.
- Status icons on page 6 are emoji with a text label, so they don't use the status palette yet. The accessibility checks below are still Phase 3 work.

## As built in stage 2 (chunk 6)

Pages 1, 3 and 4 are built from the stage 2 marts. Where the build differs from the sketches above:

- **Year filters open on the latest year** with data (2025-26 on pages 1, 2 and 4; 2021-22 on page 3), taken from the data rather than written in.
- **Page 1 has no department filter.** It pools the 10 named departments; the other pages break them down. Pooled ratios (K03, K11 %) are the sum of the parts over the sum of the bases, counted only where each department's ratio is defined, as the MetricFlow metrics pool them ([ADR 0020](../decisions/0020-metricflow-metrics-and-parity-check.md)). The underspend tile shows the latest plan year whatever the filter says. K21 is a "stage 3" note.
- **Page 3's bridge is a contribution waterfall,** not plan → variances → outturn. The named 10's final plans are about £230bn and their underspends about £1bn, so a zero-based plan-to-outturn bridge would show nothing but two tall bars. Instead each department's underspend stacks onto the last, ending at the named-10 total; the plan and outturn totals are in the answer sentence. Evidence has no waterfall component, so it's an ECharts stacked bar with a transparent base, and the step arithmetic is done in SQL.
- **Page 3's carry-forward meter list is ranked bars of K13** (net carry-forward over the limit), with the limit as a line at 100%; the £ figures are in the table.
- **Page 4's forecast path is two charts.** K14 (controllable spend) is drawn against the final return, the basis K15 grades. K17 (final plan less the control-total forecast) is drawn against the K12 limit. The plan includes items like depreciation that controllable spend leaves out, so one chart with the plan as a reference line would mix two bases.
- **Page 4's scatter uses colour, not shape, for the carry-forward position** (above the limit, at or below, no comparison: three categories). Evidence's scatter can't vary the marker shape by series. The selected department's years are small dark points with the selected year labelled; r and n are in the caption. Page 4 also shows the wording rule result ([ADR 0025](../decisions/0025-late-spend-up-revisions-and-wording-rule.md)).
- `mart_wording_rule` always returns its two variant rows (worded "insufficient data" when there are no department-years), because Evidence can't read back an empty table.

## As built in stage 3 (chunk 7)

Page 5 is new, and pages 1, 2 and 6 lose their "not built yet" notes. Where the build differs from the sketches above:

- **Page 2's cash vs accruals is dots per year, not a monthly line.** One chart pairs the March index of comparable accruals (K30) and cash (K07) for each year, and a second shows the next April's cash index (K08). A monthly indexed line would need each month divided by the run rate on the page. Years outside the coverage band have no dots; the table and the answer sentence give `coverage_status`. K08 has its own chart because the checked palette has two series colours.
- **Page 5 has no category share dumbbell.** Contribution already says which categories make up the March excess. The top supplier table is a category table (ADR 0031).
- **Page 5's "All named departments"** reads `mart_march_detail_pooled`, so contribution is pooled in dbt, not on the page. The K19 tile shows public-sector payments in March against the monthly average in £, for department-years with a complete year, rather than an index.
- **Page 5's HHI chart uses short labels** (CO, DfE, DfT, DHSC, …), because the axis cuts off full names. The table carries both. A typical month (grey) is context; March is the accent.
- **Page 6's coverage grid is department × year,** each cell showing months covered with an icon and words, the missing months, and K25. Only MoD's March 2018 is missing, so a month grid would be 119 ticks and one gap.
- Long category names are cut off at the left of page 5's contribution chart ("custody, probation and asylum services"); the table has them in full.

## Evidence and the semantic layer: who builds what

| | Evidence (public site) | MetricFlow semantic layer (in the dbt project) |
|---|---|---|
| Pages | All 6 | None: it defines the metrics, it doesn't draw them |
| Purpose | The public story, with the written answers | Every KPI defined once as code (ratio metrics of numerator and denominator), queryable with `mf query` and checked against the marts in CI ([ADR 0014](../decisions/0014-metricflow-semantic-layer.md)) |
| Data | Metric marts + slim detail table | Gold star schema + metric marts |

## Accessibility checklist (checked in Phase 3)
- Colour-blind validation of the accent, grey and diverging palettes (validator script), in light and dark mode.
- Every chart has a table view. Values are never colour-only or hover-only.
- Keyboard focus shows the same tooltip as hover.
- Text contrast meets WCAG 2.1 AA.
