# 0004. Tooling, semantic layer and test fixtures

Date: 21/12/2026. Status: accepted, **D5 amended by [ADR 0007](0007-tagged-data-releases.md)**: tagged data releases built by hand until stage 3, then a monthly schedule. **D3 amended by [ADR 0011](0011-streaming-xlsx-reader.md)**: the OSCAR II XLSX files use a streaming reader on the standard library, not python-calamine. **D4 amended by [ADR 0014](0014-metricflow-semantic-layer.md)**: metric logic stays in the marts, and an open-source MetricFlow semantic layer (Apache 2.0 since October 2025) defines the same metrics, checked against the marts in CI. The Power BI spot check is dropped. **Node.js for Evidence amended by [ADR 0018](0018-legacy-evidence-for-the-public-site.md)**: Legacy Evidence 40.1.8, pinned, reading the data release's Parquet.

## Context
The [data model](../design/04-data-model.md) needs a warehouse, a transform tool, an ingestion stack, somewhere for metric logic to live, a scheduler and test data. Constraints: free tools only (ADR 0001), macOS arm64, and a public Evidence site plus a Power BI model on the same gold layer.

## Decision

| # | Area | Decision | Rejected alternative |
|---|---|---|---|
| D1 | Warehouse | DuckDB (single file) + Parquet | Postgres in Docker (needs a server, and the UFC project already shows it); Azure SQL (costs money) |
| D2 | Transform | dbt-core + dbt-duckdb | SQLMesh (less recognised in job adverts) |
| D3 | Ingestion | Python with uv; `httpx` for downloads; `python-calamine` for XLS, XLSX and ODS | pandas + openpyxl + odfpy (three libraries, slower) |
| D4 | Metric logic | dbt metric marts that store numerator and denominator next to each ratio. BI tools only recompute ratios of sums, and display non-additive metrics (HHI, forecast error) as precomputed | dbt Semantic Layer / MetricFlow (serving metrics to BI tools needs dbt Cloud, which is paid) |
| D5 | Orchestration | A small Python CLI run by a scheduled monthly GitHub Action that refreshes the data and redeploys the site | Dagster (shown in the Q2C project; too heavy for a monthly batch) |
| D6 | Test data | Commit trimmed real files (a few KB each) under `tests/fixtures/`, with Open Government Licence attribution | Synthetic fixtures (miss the real formatting mess) |

Dependencies approved: `duckdb`, `dbt-core`, `dbt-duckdb`, `httpx`, `python-calamine`, `pytest`, `ruff`, `sqlfluff`, plus Node.js for Evidence.

## Consequences
- The only data committed to git is the fixtures. Full downloads stay in gitignored `data/`. This is an exception to the project's "don't commit downloaded data" rule, allowed by the licence.
- CI never downloads the full data. It runs everything on the fixtures. The monthly refresh job is the only one that downloads.
- Power BI agreement with the marts is checked by a scripted spot check at release, not in CI. CI checks the model structure only.
- With no Dagster, this project shows lightweight scheduling (GitHub Actions cron) rather than asset orchestration. Q2C already shows that skill.
