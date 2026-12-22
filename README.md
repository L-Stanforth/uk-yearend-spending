# UK year-end spending

Do UK central government departments rush to spend before 31 March, and do their own forecasts see it coming?

This is a finance analytics project, framed the way an FP&A or spend analytics team would approach it. It measures how March spending compares with the rest of the year, tests whether the March spike is behaviour or year-end bookkeeping (using pay, which can't be rushed, as a control), compares outturn with budgets and forecasts, and looks at what gets bought in March.

**Status:** building (Phase 2, stage 1). The OSCAR I download step and bronze loader are in, and so is the start of the dbt project: staging, the status rule, three seeds and the first metric mart, `mart_phasing` (March indices, the pay and non-pay split and the Period 0 share, for 2016-17 to 2021-22). The other marts and the other sources come next.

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

Download the OSCAR I extracts listed in `sources/oscar1.csv` and load them into bronze:

```zsh
uv run python -m uk_yearend_spending.ingest.fetch
```

Each zip lands in its own folder under `data/landing/`, named by year and release (e.g. `oscar1_2019-20_2021-11/`). It downloads to a temporary file first and is only renamed into place once its size, and its sha256 where the list has one, match, so a broken download never looks complete. The loader then streams each zip into text-only Parquet under `data/bronze/`: the raw rows, any rejected rows and a manifest, each named by the sha256 of the extracted file. Running it again skips anything already downloaded or loaded. To load a single zip by hand, use `uv run python -m uk_yearend_spending.ingest.oscar1 <zip> --source-url <url>`.

HM Treasury republishes each year in later releases, so the list holds both the November 2021 and November 2022 extracts for 2017-18 to 2020-21. Everything in the list is downloaded and loaded, but its `is_selected` column picks the one file per year that dbt reads ([ADR 0010](docs/decisions/0010-oscar-i-vintage-per-year.md)). dbt tests fail if a year has no selected file, more than one, or a selected file that isn't loaded.

Then build the dbt models and run their tests. dbt reads the bronze Parquet and writes `data/warehouse.duckdb`:

```zsh
cd dbt
uv run dbt build
```

`uv run pytest` also loads the trimmed fixture into a throwaway bronze folder and runs `dbt build` on it, so the models get checked without the full download.

The seeds in `dbt/seeds/` (the release calendar, account flags and included groups) are generated from the selected files in bronze. After loading a new year or changing the selection, regenerate them from the repo root and review the diff:

```zsh
uv run python scripts/build_seeds.py
```

## Planned stack

Python (uv, httpx) for ingestion, DuckDB and Parquet for storage, dbt for transformations, tests and the metric layer, an Evidence.dev site on GitHub Pages, and a Power BI semantic model kept in git as PBIP/TMDL. GitHub Actions for CI. Everything is free and runs locally.

## Data and licence

All data is public and published under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/): HM Treasury's OSCAR outturn, plans and in-year forecast returns, and departments' monthly spend over £25k. Contains public sector information licensed under the Open Government Licence v3.0. Downloaded data isn't committed, apart from small trimmed test fixtures in `tests/fixtures/`; the pipeline downloads it reproducibly.
