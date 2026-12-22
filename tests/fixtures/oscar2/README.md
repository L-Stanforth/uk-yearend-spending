# In-year (MFO) fixture

`Transparency_MFO_In_Year_data_2021-22_trimmed.zip` is a trimmed copy of HM Treasury's in-year returns for 2021-22, from the November 2022 OSCAR release ([source zip](https://assets.publishing.service.gov.uk/media/63726fc48fa8f5595a49c089/Transparency_MFO_In_Year_data_2021-22.zip)). It keeps five of the 13 CSV members under their original names (R01, R03, R11, R12 and R13), byte for byte, each with its header and:

- in R01, R03, R11 and R12, the first three rows of each group, where the groups are department × status × month (March or not) × cost type (pay, non-pay RDEL, other) for three departments:
  - DfT (`DFT004.GROUP`), Confirmed in every return.
  - HM Treasury (`HMT087.GROUP`), missing from R01 and entirely Locked in R03.
  - Home Office (`HOF034.GROUP`), Confirmed in these four returns.
- the Wales Office (`WOF091.GROUP`), which is missing from R01 and entirely Locked in R12 and R13: the first three rows of each group in R12, and **every** R13 row. R13 holds no other department.

Every R13 row of the Wales Office is also in the trimmed OSCAR I extract for 2021-22 (`../oscar1/2022_OSCAR_Extract_2021_22_trimmed.zip`), so the era cross-check compares complete figures. Statuses are written in title case here (`Confirmed`, `Locked`), not in capitals as in OSCAR I. 306 rows in all.

Rebuild both 2021-22 fixtures from the full downloads with:

```zsh
uv run python scripts/trim_oscar2_fixture.py
```

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
