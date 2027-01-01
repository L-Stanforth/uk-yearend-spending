# 0040. MetricFlow metrics count only the included groups, and the parity check makes sure of it

Date: 01/01/2027. Status: accepted. Amends [ADR 0020](0020-metricflow-metrics-and-parity-check.md) (what a metric's rows and filter must hold). Decided in the Phase 3 code review, finding 5.1 in [phase-3-code-review.md](../reviews/phase-3-code-review.md).

## Context
`mart_phasing` and `mart_budget_outturn` hold every OSCAR group, with `is_included` marking the ones in doc 03's scope (ADR 0006: devolved and parliamentary bodies are out). The site filters on it. The MetricFlow metrics over those marts filtered only on cost type, and their meta `rows` did the same, so the parity check compared one unfiltered answer with another and passed. Anyone querying the semantic layer got an answer outside the scope: 2020-21 pooled K03 was 1.546 against 1.352 for the included groups, and K04 £23.4bn against £13.1bn.

## Options considered
- **Filter each metric on `is_included`, and make the check require it** (chosen). The filter goes in the metric, where `mf query` applies it by default, and in `rows`, where the check reads the mart. The check also fails any metric on a semantic model with an `is_included` dimension whose `rows` leave it out, so a new metric can't miss it.
- **Filter in the semantic model's SQL.** MetricFlow reads a model by `ref`, so this needs a view per mart just for the semantic layer: more to keep in step, and the excluded groups disappear from every query, including one that wants them.
- **Leave it to whoever queries.** The default answer would still be the wrong one.

## Decision
1. Every metric over `mart_phasing` or `mart_budget_outturn` filters on `is_included = TRUE`, and its meta `rows` adds `is_included`.
2. `uk_yearend_spending.semantic` reports an error for any KPI metric on a model with an `is_included` dimension whose `rows` don't mention it.
3. The synthetic parity test marks about a third of those marts' rows as not included, so a metric filter that doesn't match its `rows` fails.

## Consequences
- `mf query` now agrees with the site: 2020-21 K03 1.352, K04 £13.1bn. (The review quoted £13.2bn for K04, which counts only groups with a March index, as the home page does. K04 is additive, so the metric sums every included row.)
- The other marts with metrics (`mart_pay_accounts`, `mart_cash_comparison`, `mart_march_detail`) hold only the named departments, so they have no `is_included` column and need no filter.
- Taking the filter off one metric fails the synthetic test; taking it off `rows` too fails the check.
