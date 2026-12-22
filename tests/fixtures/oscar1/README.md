# OSCAR I fixtures

Both are trimmed copies of HM Treasury's OSCAR I extract for 2019-20. Each keeps the header and the first few rows of each group, byte for byte: Plans, R11, R12 and R13 (including `Period 0`) for the Home Office and DfT, with pay (`STAFF COSTS`) and non-pay RDEL rows, plus a few non-confirmed, `TYPE_BUDEX` and multi-line rows from other departments.

- `2022_OSCAR_Extract_2019_20_trimmed.zip`, from the November 2022 release ([source zip](https://assets.publishing.service.gov.uk/media/63726ef58fa8f559639d5af2/2022_OSCAR_Extract_2019_20.zip)), the file dbt reads for 2019-20 (ADR 0010). 249 of the 1,917,436 rows, with `DRAFT` rows.
- `2021_OSCAR_Extract_2019_20_trimmed.zip`, from the November 2021 release ([source zip](https://assets.publishing.service.gov.uk/media/6192609de90e070441bcf64a/2021_OSCAR_Extract_2019_20.zip)). 254 of the 1,920,915 rows, with `DRAFT` and `PROPOSED` rows. The loader tests use it, and the dbt test loads it as the unselected release.

Rebuild them from the full downloads with:

```zsh
uv run python scripts/trim_oscar1_fixture.py
uv run python scripts/trim_oscar1_fixture.py \
    --source data/landing/oscar1_2019-20_2021-11/2021_OSCAR_Extract_2019_20.zip \
    --target tests/fixtures/oscar1/2021_OSCAR_Extract_2019_20_trimmed.zip
```

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
