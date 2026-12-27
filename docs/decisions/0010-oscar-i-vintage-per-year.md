# 0010. One OSCAR I vintage per year

Date: 22/12/2026. Status: accepted. Decided in stage 1, chunk 4, after comparing the downloaded files and before the spike test was run.

## Context
HM Treasury republishes each OSCAR I year in later annual releases. For FY 2017-18 to 2020-21 there are two copies: one in the November 2021 release and one in the November 2022 release. Loading both would double count, so each year needs exactly one file. All ten files were downloaded and loaded into bronze, and compared after applying the status rule:

- **R12, and R13 months 1–12 (March included), are identical in both copies for 9 of the named 10 departments.** The differences sit in R13 Period 0, the year-end adjustments that ADR 0006 already keeps out of March.
- **The November 2021 copy of 2020-21 isn't final.** Its R13 carries about 1,100 Draft or Proposed rows and fewer than half the Period 0 rows of the November 2022 copy.
- **DfT is the exception.** The November 2022 copies drop about 270–295 R12 and R13 rows from DfT's Maritime ALB and Transport Security segments in every year: at most 0.14% of DfT's RDEL. The reason isn't published.
- **2021-22 exists only in the November 2022 release,** and that file holds Plans and R13 but **no R12**. 2016-17 is only in the November 2021 release on the approved download list.
- Group names are restated to current labels in later releases (e.g. CLG085 appears as DLUHC). Group membership isn't restated.

## Options considered
- **A. November 2022 for 2017-18 to 2021-22, November 2021 for 2016-17** (chosen).
- **B. November 2021 wherever it exists** (2016-17 to 2020-21), November 2022 for 2021-22 only. Keeps DfT's dropped segments, but uses a provisional 2020-21 outturn.
- **C. November 2021 for 2016-17 to 2019-20, November 2022 for 2020-21 and 2021-22.** Keeps DfT's segments in most years, but mixes vintages more and loses the later Period 0 figures.

## Decision
Use the November 2021 file for 2016-17 and the November 2022 files for 2017-18 to 2021-22. The choice is the `is_selected` column in the committed source list `sources/oscar1.csv`. Every file is still downloaded and kept in bronze, so the comparison can be rerun, but dbt reads only the selected file for each year.

## Consequences
- Final figures for 2020-21; Plans and outturn come from one extract for five of the six years; the vintage is the latest one, which is what K24 reconciles against PESA.
- DfT is missing two small segments (up to 0.14% of its RDEL) in 2017-18 to 2021-22. Stated as a known gap on the data and method page.
- 2019-20, the year chunks 1–3 were built on, moves from the November 2021 file to the November 2022 file. That changes nothing in R12 or in March, except DfT by about 0.06%.
- **2021-22 has no OSCAR I R12**, so its first-reported March must come from the in-year (MFO) file, a different source from the other years. That's chunk 5, and the era cross-check (2021-22 OSCAR I R13 against the final in-year return) applies.
- Loading the November 2022 files needs Info-ZIP `unzip` with Deflate64 support, because Python's `zipfile` can't read Deflate64. It's built into macOS; CI runners must be checked (chunk 10).
