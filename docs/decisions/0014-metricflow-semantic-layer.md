# 0014. MetricFlow semantic layer instead of Power BI

Date: 24/12/2026. Status: accepted. Built in stage 2 as [ADR 0020](0020-metricflow-metrics-and-parity-check.md) records (null-rule measures, cost-type filters, the parity check). Amends [ADR 0001](0001-project-scope-and-tooling.md) (BI: hybrid) and [ADR 0004](0004-tooling-and-semantic-layer.md) D4 and its consequences. Closes the open question of how to get Windows for Power BI Desktop.

## Context
ADR 0001 planned a Power BI semantic model (PBIP/TMDL in git) on the same gold layer as the Evidence site, unpublished, because the project uses free tools only. Authoring it needs Power BI Desktop, which is Windows-only, and this project is built on an Apple Silicon Mac. Checked on 24/12/2026:

- Power BI Desktop is free, and Microsoft now lists Windows on Arm as supported (it needs the September 2025 cumulative update).
- The virtual machine software is free (UTM, VMware Fusion Pro) and so is the Windows 11 Arm installer, but **a licensed Windows install costs about £120 (Home) to £220 (Pro)** from Microsoft's UK store. Running it unactivated isn't licensed use.
- The Power BI service and Fabric need a work or school account, so a personal account can't use them, free or on trial.
- TMDL can be written by hand in VS Code, but without Desktop the model can never be opened, refreshed or checked.

ADR 0004 D4 rejected MetricFlow because serving metrics to BI tools needed paid dbt Cloud. Since then (October 2025), dbt Labs has released MetricFlow under Apache 2.0 from version 0.209.0. Its hosted Semantic Layer APIs are still part of dbt's paid platform, but the engine and the `mf` command run locally.

I use Power BI every day at work, so the portfolio gains less from showing it again than from showing a semantic layer defined as code and tested in CI.

## Options considered
- **A. MetricFlow semantic layer in the dbt project** (chosen).
- **B. Keep Power BI and buy a Windows licence.** Breaks the free-tools rule, and the model still can't be published.
- **C. Tableau Public.** Free and native on Apple Silicon, but a dashboard tool rather than a semantic model in git, with limited connectors.
- **D. Hand-written TMDL with no Desktop.** An unchecked model in a portfolio is worse than none.

## Decision
1. Drop the Power BI semantic model. The BI layer is the **Evidence site plus a MetricFlow semantic layer** in the dbt project: semantic models over the metric marts and gold star schema, and every KPI with a ratio defined as a MetricFlow ratio metric (numerator and denominator), so ratios are always ratios of sums.
2. **Metric logic still lives in the dbt metric marts** (ADR 0004 D4 stands). MetricFlow is the governed, queryable definition of the same metrics. A CI test queries each metric through `mf query` on the fixtures and checks it against the mart column, replacing the Power BI spot check at release.
3. Dependency: `dbt-metricflow` (Apache 2.0) with the DuckDB extra. Tried on a scratch copy of this project on 24/12/2026 with `dbt-metricflow` 0.16.0, `metricflow` 0.214.0, dbt-core 1.12.8, dbt-duckdb 1.12.0 and Python 3.14.11: `mf validate-configs` passed against the warehouse, and `mf query` for the March index (K03) matched `mart_phasing` for DfE in every year.
4. Built in stage 2, where the Power BI work was planned. The Windows VM check is closed.

## Consequences
- Everything runs natively on macOS and in CI; the free-tools rule holds.
- Lost: DAX, Power Query and row-level security in the portfolio. The wireframe's "finance business partner" role was a demonstration only, since the data is public. Power BI stays on my CV from work.
- Fiscal years: MetricFlow's time dimensions are calendar-based, so each row needs a date for the start of its financial year (1 April), and year labels must be shown as FY 2016-17, not 2016. The semantic layer also needs a `metricflow_time_spine` model.
- dbt's own MetricFlow README still calls it "source-available", while the package metadata says Apache 2.0. The installed packages declare `Apache-2.0`, which is what this decision relies on.
- Doc 04's serving section, its CI test table and doc 05's "who builds what" table change to match.
