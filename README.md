# UK year-end spending

Do UK central government departments rush to spend before 31 March, and do their own forecasts see it coming?

This is a finance analytics project, framed the way an FP&A or spend analytics team would approach it. It measures how March spending compares with the rest of the year, tests whether the March spike is behaviour or year-end bookkeeping (using pay, which can't be rushed, as a control), compares outturn with budgets and forecasts, and looks at what gets bought in March.

**Status:** all three build stages are done and the project runs end to end locally. It isn't published yet. Every metric in the [KPI definitions](docs/design/03-kpi-definitions.md) is built. The data covers 2016-17 to 2025-26, except monthly figures for 2023-24, which HM Treasury hasn't published.

- **Stage 1, done:** HM Treasury's OSCAR data, the March indices, and the test of whether the March spike is behaviour or bookkeeping.
- **Stage 2, done:** outturn against budgets, and how accurate departments' own forecasts are.
- **Stage 3, done:** 2,726 departmental spend files, cash against accruals, and what gets bought in March.
- **Next:** upload the data release, put the site on GitHub Pages and write up the finding.

## Design

| Document | What it covers |
|---|---|
| [Data source assessment](docs/design/01-data-source-assessment.md) | Sources, licences, coverage and quirks |
| [Stakeholder brief](docs/design/02-stakeholder-brief.md) | Who it's for and the four questions |
| [KPI definitions](docs/design/03-kpi-definitions.md) | Every metric (K01–K37), with formulas and null rules |
| [Data model](docs/design/04-data-model.md) | Medallion layers, star schema, metric marts, tests |
| [Dashboard wireframes](docs/design/05-dashboard-wireframes.md) | Page layouts and chart choices |
| [Decisions](docs/decisions/) | Architecture decision records, one per non-obvious choice |

## Running it

You need [uv](https://docs.astral.sh/uv/). It installs the pinned Python (3.14.11) and the dependencies. You also need Info-ZIP `unzip`, which ships with macOS and most Linux distributions: the November 2022 OSCAR I extracts are compressed with Deflate64, which Python's `zipfile` can't read.

```zsh
uv sync
uv run pytest
```

Download every file in the source lists and load it into bronze: HM Treasury's OSCAR files (`sources/oscar1.csv`, `sources/oscar2_inyear.csv` and `sources/oscar2_annual.csv`), departments' £25k spend files (`sources/spend25k.csv`), the reference tables and departments' annual reports. **The first run takes over an hour.** It downloads about 3.5 GB in 2,891 files, 2,824 of them £25k files, and pauses for 1.5 seconds before each one to keep to GOV.UK's access rules.

```zsh
uv run python -m uk_yearend_spending.ingest.fetch
```

Each file lands in its own folder under `data/landing/`, named by source list, year and release (e.g. `oscar1_2019-20_2021-11/`, `oscar2_inyear_2025-26_2026-11/`). It downloads to a temporary file first and is only renamed into place once its size, and its sha256 where the list has one, match, so a broken download never looks complete. The loaders then stream each file into text-only Parquet under `data/bronze/`: the raw rows (`oscar1_raw/` or `oscar2_inyear_raw/`), any rejected rows and a manifest, each named by the sha256 of the extracted file. The in-year returns carry their return number (R00 to R13) only in their file names, so the loader adds it as a `return_code` column and stops on any file name it can't read. Running it again skips anything already downloaded or loaded. To load a single file by hand, use `uv run python -m uk_yearend_spending.ingest.oscar1 <zip> --source-url <url>` or `uv run python -m uk_yearend_spending.ingest.oscar2 <zip or xlsx> --source-url <url>`.

HM Treasury republishes each year in later releases, so `sources/oscar1.csv` holds both the November 2021 and November 2022 extracts for 2017-18 to 2020-21. Everything in it is downloaded and loaded, but its `is_selected` column picks the one file per year that dbt reads ([ADR 0010](docs/decisions/0010-oscar-i-vintage-per-year.md)). dbt tests fail if a year has no selected file, more than one, or a selected file that isn't loaded. 2021-22 is in both eras: dbt takes its Plans and R13 from OSCAR I and R1 to R12 from the in-year returns, and a test checks that the two copies of R13 agree month by month within ±1% or £50m.

The GOV.UK organisations list isn't a file, so it has its own command, which pages through the API and loads a snapshot (the ONS public sector classification guide comes with `fetch`, from `sources/reference_pscg.csv`). Together they give each £25k supplier its recipient sector ([ADR 0029](docs/decisions/0029-recipient-sector.md)):

```zsh
uv run python -m uk_yearend_spending.ingest.organisations
```

Then build the dbt models and run their tests. dbt reads the bronze Parquet and writes `data/warehouse.duckdb`:

```zsh
cd dbt
uv run dbt build
```

`uv run pytest` also loads the trimmed fixtures from both eras into a throwaway bronze folder and runs `dbt build` on them, so the models get checked without the full download.

The seeds in `dbt/seeds/` (the release calendar, account flags and included groups) are generated from the files both source lists select. After loading a new year or changing the selection, regenerate them from the repo root and review the diff:

```zsh
uv run python scripts/build_seeds.py
```

Built data is published as a tagged data release ([ADR 0007](docs/decisions/0007-tagged-data-releases.md), [ADR 0017](docs/decisions/0017-release-packaging-and-kpi-check.md)). After `dbt build` passes, package it from the repo root:

```zsh
uv run python -m uk_yearend_spending.release --tag data-2026-11-r3
```

That writes `data/release/<tag>/`: one flat folder of Parquet files and a `manifest.csv` with each file's rows, size and sha256, ready to upload as GitHub Release assets. Every bronze table and dbt relation must be listed in `release/allowlist.csv` as `publish`, `rebuild` or `never`, or the build stops (test T5). The scan then reads every file's columns and stops the build if any looks like supplier or £25k line-level data (`supplier`, `transaction_number`, `description` and the rest), or if there are more files than GitHub's 1,000 assets per release ([ADR 0032](docs/decisions/0032-release-column-check-and-asset-limit.md)), so nothing with supplier names can ship by accident. An existing tag is never overwritten: a rebuild from the same November OSCAR release gets the next suffix (`-r2`, `-r3`; [ADR 0026](docs/decisions/0026-release-revision-tags.md)).

Every metric column in the dbt models carries its KPI ID in `meta`. After `dbt parse`, this checks the IDs against the catalogue in [doc 03](docs/design/03-kpi-definitions.md), both ways (test T6):

```zsh
uv run python -m uk_yearend_spending.kpi_meta
```

The dbt project also defines the KPIs as a [MetricFlow](https://docs.getdbt.com/docs/build/about-metricflow) semantic layer (`dbt/models/semantic/`, [ADR 0014](docs/decisions/0014-metricflow-semantic-layer.md), [ADR 0020](docs/decisions/0020-metricflow-metrics-and-parity-check.md)). Every ratio KPI is a ratio of the mart's own numerator and denominator, counted only where the mart's ratio is defined. Query it from `dbt/` after a build, for example the pay and non-pay March indices by year:

```zsh
uv run mf query --metrics pay_march_index,non_pay_march_index --group-by metric_time__day
```

This checks every KPI metric against its mart column, at the mart's grain and pooled by year:

```zsh
uv run python -m uk_yearend_spending.semantic
```

The public site is a [Legacy Evidence](https://legacy-docs.evidence.dev) project in `site/` ([ADR 0018](docs/decisions/0018-legacy-evidence-for-the-public-site.md)). It reads the pinned data release (`data-2026-11-r3`, set in `site/package.json`) straight from its Parquet files. It needs Node.js; Evidence's usage telemetry is switched off in `site/evidence.settings.json`:

```zsh
cd site
npm install
npm run sources
npm run dev
```

`npm run build:strict` builds the static site into `site/build/` and fails on any query error. `uv run pytest` also builds it from a release made from the trimmed fixtures (skipped locally if `site/node_modules` is missing, but required in CI).

## Continuous integration

Every pull request runs `.github/workflows/ci.yml` ([ADR 0019](docs/decisions/0019-pull-request-ci.md)) on the trimmed fixtures only, so CI never downloads source data. It runs ruff, sqlfluff and pytest, and pytest covers the dbt build on the fixtures, the Deflate64 unzip path, release packaging (T5), the K-ID check (T6), the MetricFlow parity check and the Evidence site build. To run the same checks locally:

```zsh
uv run ruff check . && uv run ruff format --check .
uv run sqlfluff lint dbt/models dbt/macros dbt/tests site/sources
uv run pytest
```

The SQL style lives in `.sqlfluff`: DuckDB dialect, UPPERCASE keywords and functions, and qualified columns wherever a select reads more than one table.

## Stack

Python (uv, httpx) for ingestion, DuckDB and Parquet for storage, dbt for transformations and tests, MetricFlow for the semantic layer, Evidence for the site and GitHub Actions for CI. Everything is free and runs locally. GitHub Pages will host the site.

## Data and licence

All data is public and published under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/): HM Treasury's OSCAR outturn, plans and in-year forecast returns, and departments' monthly spend over £25k, with the Office for National Statistics' public sector classification guide and the GOV.UK organisations list to tell who received each payment. Contains public sector information licensed under the Open Government Licence v3.0. Downloaded data isn't committed, apart from small trimmed test fixtures in `tests/fixtures/`; the pipeline downloads it reproducibly.
