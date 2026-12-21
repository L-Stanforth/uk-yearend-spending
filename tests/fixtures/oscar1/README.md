# OSCAR I fixture

`2021_OSCAR_Extract_2019_20_trimmed.zip` is a trimmed copy of HM Treasury's OSCAR I extract for 2019-20 ([source zip](https://assets.publishing.service.gov.uk/media/6192609de90e070441bcf64a/2021_OSCAR_Extract_2019_20.zip)). It keeps the header and 254 of the 1,920,915 rows, byte for byte: Plans, R11, R12 and R13 (including `Period 0`) for the Home Office and DfT, with pay (`STAFF COSTS`) and non-pay RDEL rows, plus a few `DRAFT`, `PROPOSED`, `TYPE_BUDEX` and multi-line rows from other departments.

Rebuild it from the full download with:

```zsh
uv run python scripts/trim_oscar1_fixture.py
```

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
