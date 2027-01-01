# 0040. MetricFlow metrics count only the included groups, and the parity check makes sure of it

Date: 01/01/2027. Status: accepted. Amends [ADR 0020](0020-metricflow-metrics-and-parity-check.md) (what a metric's rows and filter must hold). Decided in the Phase 3 code review, finding 5.1 in [phase-3-code-review.md](../reviews/phase-3-code-review.md).

## Context
`mart_phasing` and `mart_budget_outturn` also hold groups outside doc 03's scope, with `is_included` marking the ones in it (ADR 0006: devolved and parliamentary bodies are out). The site filters on it. The MetricFlow metrics over those marts filtered only on cost type, and their meta `rows` did the same, so the parity check compared one unfiltered answer with another and passed. Anyone querying the semantic layer got an answer outside the scope: 2020-21 pooled K03 was 1.546 against 1.352 for the included groups, and K04 £23.2bn against £13.1bn.

## Options considered
- **Filter each metric on `is_included`, and make the check require it** (chosen). The filter goes in the metric, where `mf query` applies it by default. The check adds the same condition to the rows it reads from any mart with an `is_included` column, so a new KPI metric can't miss it.
- **Filter in the semantic model's SQL.** MetricFlow reads a model by `ref`, so this needs a view per mart just for the semantic layer: more to keep in step, and the excluded groups disappear from every query, including one that wants them.
- **Leave it to whoever queries.** The default answer would still be the wrong one.

## Decision
1. Every KPI metric over `mart_phasing` or `mart_budget_outturn` filters on `is_included = TRUE`. The numerator and denominator metrics behind the ratios stay unfiltered, as each ratio applies its filter to both; query one on its own only with both filters.
2. `uk_yearend_spending.semantic` compares every KPI metric with the mart's included rows only, whenever the mart has an `is_included` column.
3. The synthetic parity test marks about a third of those marts' rows as not included, so a metric without the filter fails.

## Consequences
- `mf query` now matches the marts' included groups: 2020-21 K03 1.352, K04 £13.1bn, RDEL and CDEL together. The site's home page pools the 10 named departments, one control total at a time, so its figures differ. K04 is additive, so the metric sums every included row, with or without a March index.
- The other marts with metrics (`mart_pay_accounts`, `mart_cash_comparison`, `mart_march_detail`) hold no excluded group (the named departments, and DExEU's 2019-20 in `mart_cash_comparison`), so they have no `is_included` column and need no filter.
- Taking the filter off any one metric fails the synthetic test.
