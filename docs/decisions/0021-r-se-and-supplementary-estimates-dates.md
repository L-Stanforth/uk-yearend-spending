# 0021. r_SE is the December return, and K09's Supplementary Estimates dates

Date: 27/12/2026. Status: accepted. Settles `r_SE` in doc 03 section 4 and K09's "as at Supplementary Estimates" (doc 03). Decided in stage 2, chunk 2.

## Context
K17 at `r_SE` decides the ADR 0006 wording rule, and K18 compares the final forecast with the forecast at `r_SE`. Doc 03 defined `r_SE` as the last return before the Supplementary Estimates deadline, and ADR 0006 called it the December return, but no one had checked which return that is. The release calendar left it blank. K09 needs a date as well: the plan "as at Supplementary Estimates".

What the data shows (OSCAR I, 2016-17 to 2020-21, whose returns carry effective dates):

| Year | Last carry-forward record | R8 submitted (median) | R9 submitted (median) | Published |
|---|---|---|---|---|
| 2016-17 | 20/01/2017 | 16/12/2016 | 23/01/2017 | 09/02/2017 |
| 2017-18 | 19/01/2018 | 20/12/2017 | 22/01/2018 | 07/02/2018 |
| 2018-19 | 25/01/2019 | 19/12/2018 | 28/01/2019 | 11/02/2019 |
| 2019-20 | 24/01/2020 | 19/12/2019 | 30/01/2020 | 12/02/2020 |
| 2020-21 | 29/01/2021 | 15/12/2020 | 02/02/2021 | 22/02/2021 |

The carry-forward (`TYPE_BUDEX`) plan records are the departments' Supplementary Estimates submissions. R9 arrives 3 to 6 days after the last of them every year, and R8 a month before.

## Options considered
- **R8, the December return** (chosen). It's the last forecast a department made before its Supplementary Estimates figures were fixed, every year.
- **R9.** It's submitted before publication, but after the January cut-off, so its forecast could already reflect the carry-forward a department had just declared.
- **A date per year, per department.** OSCAR II in-year files (2021-22 onwards) don't date their returns, so this can't be derived for those years.

For K09's date, the alternatives were the last carry-forward record, which is a property of the data and not something published, or the publication date. Records dated between the two are few and small (switches and neutral items).

## Decision
1. `release_calendar.is_r_se` is true for R8 in every year. `assert_r_se_precedes_supplementary_estimates` checks, in each year with dated returns, that R8's median submission is before the last carry-forward record and R9's is after it. Setting `r_SE` to R7 or R9 fails the check in all five years.
2. The `supplementary_estimates` seed holds each plan year's publication date (GOV.UK Content API `first_published_at`). K09 is the plan as at that date.
3. In 2021-22 and later, `r_SE` is R8 by the calendar alone. HM Treasury's monthly cycle didn't change, but those years can't be checked from the data.

## Consequences
- K17, K18 and the wording rule now have a fixed forecast point that comes before the carry-forward decision, so they can't take in the decision itself.
- 2021-22 carries carry-forward records dated 08/04/2022 and 14/04/2022, after year end. The publication-date cut-off leaves them out of K09.
- The seed only has the plan years. Adding plans after 2021-22 means adding their dates too.
