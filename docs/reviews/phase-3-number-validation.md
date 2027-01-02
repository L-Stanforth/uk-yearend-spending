# Phase 3 review, chunk 1: headline number validation

Date: 01/01/2027 on release `data-2026-11-r3`, rerun on 02/01/2027 on `data-2026-11-r4`. The £25k lines come from the local warehouse (they are never released, ADR 0007).

## What I checked
Every number the written finding will lead with: the spike test and its variants (K31 to K36), the wording rule, the budget benchmark, the implausible forecast returns, forecast bias and MAPE (K16), cash vs accruals (K07, K08, K28, K30), what gets bought in March (K20 to K22) and classification coverage (K25). They are the figures ADRs 0013, 0015, 0023 to 0025, 0037, 0041 and 0043 quote, plus the K21 tile on the site's first page.

`scripts/validate_headlines.py` recomputes each one in plain Python from the tables below, following doc 03's definitions rather than the dbt SQL. It then compares each with two things: the mart as published in the release, and the figure the ADR quotes, at the ADR's own precision. The full table is in [phase-3-headline-checks.md](phase-3-headline-checks.md). To rerun it:

```zsh
uv run python scripts/validate_headlines.py > docs/reviews/phase-3-headline-checks.md
```

| Area | Recomputed from | Checks |
|---|---|---|
| Spike test, all seven variants | `int_spike_test_department_year` (ratios of sums, placebo ranks, the outcome rules) | 31 |
| Its headline inputs | March pay and non-pay against first-reported outturn in `int_oscar_month_outturn` | 1 |
| Wording rule | `int_wording_rule_department_year` (the split on K17 against K12, and the wording) | 12 |
| Budget benchmark and K11 to K13 nulls | `mart_budget_benchmark`, the ±1% or £50m rule | 3 |
| Implausible returns (K14) | `int_oscar_return_implausible`, the 10× rule and the £100m floor | 1 |
| Forecast bias and MAPE (K16) | `mart_forecast_accuracy`, the £100m floor and the named 10 pool | 7 |
| Cash vs accruals | `int_cash_month` and `int_comparable_accruals_month` (the gate, K07, K08, K30, every row) | 17 |
| What gets bought in March | `int_private_spend_line` (category excess and index, supplier HHI, £1m lines) | 16 |
| K25 | `int_spend_line_sector` | 1 |

## Result
All 89 checks match on r4: every recomputed value with a mart figure equals it (68 of them), and every quoted figure equals the recompute.

The fixes merged since r3 moved 22 of the figures. Before I updated the quotes, every mart still matched its recompute, so the differences were all old quotes. The new ones are in [ADR 0037](../decisions/0037-empty-control-totals-and-k29-under-the-implausible-rule.md) (17 implausible returns, not 13), [ADR 0041](../decisions/0041-spend-lines-counted-twice-and-councils.md) (cash vs accruals and March) and [ADR 0043](../decisions/0043-combined-authorities-with-cut-names.md) (K25 is 0.982, not 0.979). No ADR quotes the new value of the other two, so they're checked against the mart only: DHSC 2021-22's K28 is 0.505 (0.501 on r3) and still the closest to the gate, and the median gap between March's HHI and the pooled one is +13 (+14 on r3).

The first run, on r3, found two wrong figures in the ADRs, both from the same slip:
- **ADR 0030 quoted the pooled K30 as 1.25. It is 1.27.** 1.25 pools all 59 comparable rows, including three where March or the run rate is zero or negative, so the index isn't defined. ADR 0004 and ADR 0020 pool only where the ratio is defined, as the mart does. K07 and K08's pooled figures were already right.
- **ADR 0031 quoted supplies and inventory's March index as 2.20. It is 2.21**, for the same reason: 2.20 pools rows whose index isn't defined. `mart_march_detail_pooled` gives 2.208. Research and development stays the highest at 2.67.

I corrected both ADRs. Neither changes a conclusion. On r4 the two figures are 1.26 and 2.20, pooled the right way, as ADR 0041 quotes them.

The checks can fail. Raising the floor of the cash gate to 0.55, letting a department pass on 9 placebo months instead of 10, or letting a negative supplier count in the HHI each makes between 3 and 9 checks fail on r4.

## What this doesn't cover
- **Inputs taken as given.** K23 coverage and the known gaps seed (ADR 0034), each supplier's K19 sector (K25 is checked only as a share), and the pay and non-pay split behind the spike test's monthly inputs (ADRs 0008, 0009, 0012). Only the headline's March values are checked one layer further down.
- **Not recomputed here.** K09 to K13 row by row, and K17, K18, K24, K29 and K35. ADRs 0023 and 0024 record earlier independent recomputes of K09 to K13 (DfT and MoJ, from bronze) and of all 646 funnel points from the status-resolved rows. K16 here starts from `mart_forecast_accuracy`'s forecast and outturn columns.
- **The site's sentences.** They read the marts directly, so a correct mart gives a correct sentence, but I didn't read every page for wording. Chunk 3's accessibility review goes through every page.
