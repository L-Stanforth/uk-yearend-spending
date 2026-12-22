# UK year-end spending

Do UK central government departments rush to spend before 31 March, and do their own forecasts see it coming?

This is a finance analytics project, framed the way an FP&A or spend analytics team would approach it. It measures how March spending compares with the rest of the year, tests whether the March spike is behaviour or year-end bookkeeping (using pay, which can't be rushed, as a control), compares outturn with budgets and forecasts, and looks at what gets bought in March.

**Status:** building (Phase 2, stage 1). The OSCAR I bronze loader is in, and so is the start of the dbt project: staging, the status rule, three seeds and the first metric mart, `mart_phasing` (March indices, the pay and non-pay split and the Period 0 share, for 2019-20). Downloads, the other marts and the other sources come next.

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

You need [uv](https://docs.astral.sh/uv/). It installs the pinned Python (3.14.11) and the dependencies.

```zsh
uv sync
uv run pytest
```

Downloads aren't automated yet, so put an OSCAR I zip in `data/landing/` first, then load it:

```zsh
uv run python -m uk_yearend_spending.ingest.oscar1 \
  data/landing/oscar1_2019_20/2021_OSCAR_Extract_2019_20.zip \
  --source-url https://assets.publishing.service.gov.uk/media/6192609de90e070441bcf64a/2021_OSCAR_Extract_2019_20.zip
```

This streams the zip into text-only Parquet under `data/bronze/`: the raw rows, any rejected rows and a manifest, each named by the sha256 of the extracted file. Loading the same file again changes nothing.

Then build the dbt models and run their tests. dbt reads the bronze Parquet and writes `data/warehouse.duckdb`:

```zsh
cd dbt
uv run dbt build
```

`uv run pytest` also loads the trimmed fixture into a throwaway bronze folder and runs `dbt build` on it, so the models get checked without the full download.

The seeds in `dbt/seeds/` (the release calendar, account flags and included groups) are generated from bronze. After loading a new year, regenerate them from the repo root and review the diff:

```zsh
uv run python scripts/build_seeds.py
```

## Planned stack

Python (uv, httpx) for ingestion, DuckDB and Parquet for storage, dbt for transformations, tests and the metric layer, an Evidence.dev site on GitHub Pages, and a Power BI semantic model kept in git as PBIP/TMDL. GitHub Actions for CI. Everything is free and runs locally.

## Data and licence

All data is public and published under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/): HM Treasury's OSCAR outturn, plans and in-year forecast returns, and departments' monthly spend over £25k. Contains public sector information licensed under the Open Government Licence v3.0. Downloaded data isn't committed, apart from small trimmed test fixtures in `tests/fixtures/`; the pipeline downloads it reproducibly.
