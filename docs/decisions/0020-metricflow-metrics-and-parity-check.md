# 0020. MetricFlow metrics and the parity check

Date: 27/12/2026. Status: accepted, **amended by [ADR 0040](0040-metricflow-counts-included-groups-only.md)** (KPI metrics on a mart with `is_included` filter on it, and the check requires it). Builds [ADR 0014](0014-metricflow-semantic-layer.md) (the semantic layer) and doc 04's semantic layer CI test. Decided in stage 2, chunk 1.

## Context
ADR 0014 put a MetricFlow semantic layer over the metric marts: every ratio KPI a ratio metric of its numerator and denominator, checked against the mart columns in CI. Building it over the stage 1 marts showed two things a plain ratio of sums gets wrong:

- **Cost types.** `mart_phasing` holds an `all`, a `pay` and a `non-pay` row for each RDEL department-year. A metric that sums across them counts the slice three times.
- **Null rules.** The marts leave a ratio null where its rule says so: a run rate at or below zero, March at or below zero, or the pay and non-pay floor (ADR 0012). 470 of the 1,788 `mart_phasing` rows have a run rate but no March index. A ratio of the stored numerator and denominator would give those rows a value the mart refuses.

The first version of the check also passed two broken definitions, because it read the expected rows from the metric under test and compared only at the mart's grain.

## Options considered
- **Measures that count only rows where the mart's ratio is defined** (chosen). At the mart's grain this reproduces the mart, nulls included. Pooled, it's a ratio of sums over valid rows, the same rule the spike test uses for its pooled excess.
- **Plain measures, compared only where the mart has a value.** Less YAML, but the semantic layer would then report values the marts refuse, so it wouldn't be the same definition.
- **Moving the null rules into MetricFlow.** Breaks ADR 0004 D4: metric logic lives in the marts.

## Decision
1. Each ratio measure is `CASE WHEN <mart ratio> IS NOT NULL THEN <numerator or denominator> END`, so the mart's null rules decide which rows a metric counts.
2. Every metric over `mart_phasing` filters on one cost type: K03, K03b, K04, K05, K06 and K37 on `all`, K31 and K31b on `pay`, K32 and K32b on `non-pay`. K35 is a ratio over `mart_pay_accounts`. A financial year is a time dimension on its 1 April (`fy_start`), and `metricflow_time_spine` is a view of days from 1 April 2016, listed in the release allowlist as `rebuild`.
3. Each KPI metric's `meta` states what it must equal, apart from its MetricFlow definition: the mart, the column, the rows (a SQL condition) and, for a ratio, the mart's numerator and denominator columns. `uk_yearend_spending.semantic` queries each metric through `mf query` at the mart's grain (its primary entity) and pooled by financial year, and compares both with the mart. It also fails when a built KPI that doc 04 lists as a ratio of additive parts has no metric, so each stage 2 ratio KPI needs its metric as it lands.
4. pytest runs the check twice, on the fixture warehouse and on a copy whose numerators and denominators are filled with made-up values and whose ratios are defined on about two rows in three. The fixtures alone leave K03b, K31, K32 and K35 null on every row. Four deliberate breaks (a null rule dropped from one side, a filter dropped, the wrong cost type, a metric deleted) each fail it. The same check runs on the real warehouse with `uv run python -m uk_yearend_spending.semantic`.
5. K24 and K27 get no metric. K24 is a tolerance check, not a ratio KPI, and `mart_parse_rejects` has no financial year for a time dimension. K33, K33b, K34 and K36 aren't re-aggregable (doc 04), so they stay in the marts only.

## Consequences
- The semantic layer and the marts can't drift: a changed null rule or a new cost type shows up as a parity failure.
- The meta repeats each metric's definition on purpose. It's the specification the MetricFlow YAML is tested against, so a wrong edit has to be made twice, the same way, to pass.
- MetricFlow 0.214.0 quirks the check works around: `mf query` exits 0 when a query fails (the check looks for its CSV instead), it reads the semantic manifest only from the project's own `target/` (so the check copies the project files into a temporary folder), and it names tables `"warehouse"."main"`, the DuckDB catalogue of a file called `warehouse.duckdb`.
- A separate `mf validate-configs` step isn't needed in CI: `dbt parse` validates the semantic manifest, and the parity queries touch every model, dimension, entity and metric.
