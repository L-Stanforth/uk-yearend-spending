# Phase 3 review, chunk 2: code review

Date: 01/01/2027. Code: `main` at 4786371. Data: the local warehouse built from it and release `data-2026-11-r3`.

## What I checked
I reviewed the code for correctness against the written intent in doc 03 and the ADRs, not for style. To count, a finding needs a command that shows a wrong number, null or row, or that shows a guard letting through what its ADR says it refuses. I split the code into three areas and gave each to three reviewers working independently:

| Area | Scope |
|---|---|
| A. OSCAR pipeline | loaders, staging, the null and implausible rules, phasing, the spike test, budget, forecast accuracy, revisions, the wording rule |
| B. £25k pipeline | loaders, header aliases, dates and amounts, line status, organisation map, recipient sector, expense categories, cash comparison, March detail |
| C. Publishing and guards | release build and scan, T5, T6, the MetricFlow layer, the site's source queries and pages |

The reviewers only read. They queried the warehouse read-only and ran the pytest files. Then I reran every finding with my own queries before it went in below. A finding that didn't reproduce, or that followed the ADR as written, is listed under "Dropped". Where two reviewers found the same cause, it's one finding.

## Result
17 findings: 4 high, 6 medium, 7 low. Nine of them change a number the release or the site shows (1.1, 1.2, 2.1 to 2.5, 4.1, 4.5). Nothing has leaked: no file in r3 has a supplier or £25k line-level column, and none of the `never` relations ship.

I've grouped the findings by the PR that would fix them.

### Fix group 1: forecast accuracy and revisions (OSCAR)

**1.1 A control budget with no rows in a return is published as a £0 forecast (high).**
`int_oscar_return_implausible` only totals the (return, control budget) pairs that have rows. `mart_forecast_accuracy` then counts a missing pair as £0 (`COALESCE(totals.controllable_gbp, 0)`). So a return that passes the missing-return rule, because the group filed rows for another budget, gets a forecast of £0 and an error of −100%, and the ADR 0022 test never sees it. MoD 2021-22 R2 is the clearest case. ADR 0022 already nulls its RDEL as a partial return, but it has 34 rows and none of them are CDEL, so its CDEL is measured at −100% (K17 £14,340m) in the named 10. Four return and control total pairs would be flagged if an empty budget counted as £0 inside the rule: MOD017 2021-22 R2 CDEL, DCM048 2021-22 R1 CDEL and RDEL, and HOA038 2018-19 R8 CDEL (not included). That takes ADR 0022's 13 flags to 17. It moves K16: named 10, CDEL, 10 months from n 83, bias 4.4%, MAPE 19.1% to 82, 5.6%, 18.1%. K29 and the forecast page plot the same rows.
*Fix:* build `totals` over every surviving return crossed with the group's slices, with a missing sum set to £0. Small bodies that really forecast no capital stay at £0 because they're under the £100m floor; nulling every empty slice would lose those.

**1.2 K29 uses returns that ADR 0022 nulls as implausible (medium).**
ADR 0025 says K29 is null "when that return is nulled". `mart_revisions` checks only the missing-return rule. Eight K29 rows are first reported in an implausible return. MoD 2021-22 RDEL month 2 is first reported as £20.4m against a final £3,056.7m, so its revision share reads 0.99.
*Fix:* join `int_oscar_return_implausible` and null K29 there too. An ADR note extends ADR 0022's scope from K14–K18 to K29.

**1.3 The implausible rule can compare a forecast with the outturn (low).**
`totals` has no `return_no <= 12`, so R13 is a neighbour for 91 forecast returns where R12 is null or at the start of a year. The model's own header and ADR 0022 say it never compares against outturn. Today it changes no flag.
*Fix:* add the bound, in the same CTE as 1.1.

### Fix group 2: the £25k files

**2.1 HMCTS's April 2018 file is its March file re-dated (high).**
All 496 lines of the April 2018 file match the March file on transaction number, supplier, amount and day of the month. Both total £101,859,849.44, and 281 of the April dates fall on a weekend, where March, May and June have none. `spend25k_known_gaps` has no row for it, so MoJ 2018-19 is published as complete and comparable on copied data: K23 1.0, K07 0.961, K08 0.938, K21 and 17 K20 indices. The £101.9m is counted twice.
*Fix:* a `payments` row in the known gaps seed for MOJ047 April 2018. That drops comparable years from 59 to 58 and complete years from 93 to 92; the median K07 barely moves.

**2.2 The IOPC's year-to-date files count 90 payments twice (high).**
The Home Office's IOPC files each cover the year so far. Because of that, 90 transactions with the same date text are read as two different payment dates, both kept as `line`: £5,879,806 counted twice. For example, `11/07/2024` counts on 11 July and again on 7 November. There are two causes, both in `stg_spend_line`. "Only one reading falls inside the file's months" (ADR 0028 as written) doesn't hold for a file whose months are the whole year so far. And the majority order is counted only over in-window dates, which can flip a day-first file to month first. These lines reach Home Office matched cash, K20 and K22.
*Fix:* read the order once per file over all its dates, and let the "in a later file" de-duplication match on the date text as well as the parsed date. An ADR note amends ADR 0028 for year-to-date files.

**2.3 Company names that shrink to a GOV.UK abbreviation are classed as central government (medium).**
Two reviewers found this independently. The name normaliser strips brackets and "Ltd"/"PLC", so a company whose name shortens to three or four letters can exactly match a GOV.UK organisation's abbreviation. Step 3 of the ADR 0029 cascade (exact reference) then runs before step 7 (company form). 141 lines, £10.1m, 11 names, including landlords and an IT reseller, in MoD, DfT, Cabinet Office and HMRC. They drop out of matched cash and K20–K22. No headline moves beyond rounding.
*Fix:* don't let a GOV.UK abbreviation match a spelling that has a legal form.

**2.4 Bodies whose names end in "Council" are classed as local government (low to medium).**
The ` COUNCIL$` name rule also catches a professional regulator, a refugee charity, a mediation body, a training council and a passenger watchdog. A reviewer picked 143 lines (£33.4m) by hand, which is a lower bound. A wider keyword sweep finds more but also catches real councils, so a regex guess can't settle it.
*Fix:* add the non-councils to the `supplier_sector_review` seed, reviewed by hand like the rest of it, rather than change the rule.

**2.5 DfE's funding-agency transfer stops being caught once DfE rewords it in January 2021 (medium; needs my decision).**
The `internal transfer` rule matches "including funding payment to education". From January 2021 DfE writes "including **any** funding payment…", and from August 2021 "may include any…". April to December 2020 is left out (9 rows, £639.7m). January 2021 to March 2025 is counted as `line` (51 rows, £3,843.5m, of which £1,455.6m is in March 2021). So one financial year treats the same row two ways. Treated like the earlier rows, DfE 2020-21's K07 falls from 1.24 to 0.96 and ADR 0030's "46 of 56" becomes 47. The open question is whether the reworded row is still the transfer or a bundle of genuine redacted payments.
*Fix:* depends on that answer; either way, one rule for the whole run of rows.

**2.6 Two real MoD payments are labelled `total row` (low, no KPI effect).**
In MoD's November–December 2016 emergency payments file, two undated lines with a named supplier and a transaction number in sequence (£76.8m together) pass the "at least 5% of the file" test for a total row. ADR 0028 says these undated MoD payments are real. They have no month either way, so only the labels and the data quality counts change.
*Fix:* treat an undated line with a supplier and a transaction number as a line.

### Fix group 3: the release scan

**3.1 The column scan misses the names bronze £25k files actually use (high).**
ADR 0032's scan matches the canonical names (`supplier_name`) and the prefixes `supplier_`, `payee` and `invoice`. Bronze `spend_line_raw` keeps the tidied header names, with spaces: `supplier name`, `transaction number`. Run over the real bronze folder, the scan passes 257 of 2,726 files. A synthetic release with `spend_line_raw` set to publish builds and ships supplier names. Today the allowlist still stops it, so nothing leaked, but the second guard doesn't hold. The test meant to tie the scan to the header seed checks the seed's canonical columns, not its aliases.
*Fix:* compare against the seed's aliases as well, with spaces treated as underscores, and make the test check every alias.

**3.2 The scan doesn't check list and map column names (low).**
The schema query keeps only the innermost fields, so a column `supplier VARCHAR[]` is seen as `element` and passes.
*Fix:* check every level's name.

### Fix group 4: the site

**4.1 What gets bought: the pooled rows show amounts that don't make up the index (medium).**
The "all departments" rows show `march_gbp` and `run_rate_gbp` over every department. The index beside them pools only the departments where the category's index is defined. In 13 of 198 rows, March over the run rate shown is more than 0.05 from the index; the worst shows £0.0m in March against a £7.2m run rate, with an index of 3.37. The mart already has `index_march_gbp` and `index_run_rate_gbp`.
*Fix:* show those.

**4.2 The K11 trend chart loses the highlight for renamed departments (low).**
The series name is that year's department name; the colour key is the latest name over all years, including years with no plans. Four departments renamed after 2021-22 lose the highlight, and CLG085 splits into two lines.
*Fix:* use the dropdown's name for both, as the forecast page does.

**4.3 Phasing gives the wrong reason for some missing pay and non-pay indices (low).**
The "n/a" note calls a slice too small only when its run rate is ≤ 0 or March is positive. It never compares the run rate with the floor (£2m a month or 5% of RDEL). 12 final-return and 6 first-reported rows say "net credit in March" where the reason is "too small".
*Fix:* check the floor first, as the comment says.

**4.4 Data and method still says the wording rule hasn't been run (low).**
It was run and approved on 27/12/2026 (ADR 0025), and the Forecast accuracy page shows the result.
*Fix:* update the paragraph.

**4.5 The home page compares 2024-25 with 2022-23 as "vs year before" (low).**
`lag()` runs over the published years, and 2023-24 isn't published.
*Fix:* no comparison when the previous year is missing.

### Fix group 5: the semantic layer

**5.1 MetricFlow metrics pool devolved and parliamentary bodies (medium).**
The `mart_phasing` and `mart_budget_outturn` metrics filter on cost type but never on `is_included`, and their meta `rows` do the same, so the parity check passes. The default answer is out of doc 03's scope: 2020-21 pooled K03 is 1.546 against 1.352 for included groups, and K04 is £23.2bn against £13.1bn. The site reads the marts directly, so it isn't affected.
*Fix:* add `is_included` to those filters and their `rows`.

## Dropped
- **Payments in two files (£25k):** 35 keys with the same date, supplier and amount appear as `line` in two files (£6.7m). Nothing showed they're duplicates rather than genuine repeat payments.
- **IOPC lines that share a transaction number but differ in amount or date (83):** not shown to be double counts. 2.2 covers the ones that are.
- **Mixed-format files where both readings fall inside the window:** the majority order decides, as ADR 0028 says. Example: 32 MoJ lines (£7.0m) in June 2025 read as May.

## What this review didn't cover
- The site build itself, and page prose against doc 05 beyond the queries above. Chunk 3 (accessibility) builds and reads every page.
- `tests/test_dbt.py`, the fixture dbt build; CI runs it.
- `mf query` against the real warehouse: one reviewer ran it on a copy.
- Sector assignments one by one beyond the cases above, and XLSX edge cases the real files don't contain.

## What happened next
The five groups merged on 01/01/2027 and fixed 16 of the 17 findings:

| Group | PR | Decision |
|---|---|---|
| 1. Forecast accuracy and revisions | [#10](https://github.com/L-Stanforth/uk-yearend-spending/pull/10) | [ADR 0037](../decisions/0037-empty-control-totals-and-k29-under-the-implausible-rule.md) |
| 2. The £25k files | [#11](https://github.com/L-Stanforth/uk-yearend-spending/pull/11) | [ADR 0038](../decisions/0038-spend-file-review-fixes.md) |
| 3. The release scan | [#12](https://github.com/L-Stanforth/uk-yearend-spending/pull/12) | [ADR 0039](../decisions/0039-release-scan-reads-every-header.md) |
| 4. The site | [#13](https://github.com/L-Stanforth/uk-yearend-spending/pull/13) | none needed |
| 5. The semantic layer | [#14](https://github.com/L-Stanforth/uk-yearend-spending/pull/14) | [ADR 0040](../decisions/0040-metricflow-counts-included-groups-only.md) |

Finding 2.6 stays as a known limit, as it changes no KPI. For 2.5, I decided DfE's row is the transfer up to July 2021 and payments from August 2021.

Groups 1 and 2 changed published numbers, and so did later fixes to the £25k files (ADRs 0041 to 0046). Release `data-2026-11-r4` has them all, and the headline figures are checked against it in [phase-3-number-validation.md](phase-3-number-validation.md).
