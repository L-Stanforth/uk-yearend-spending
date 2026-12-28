# 0028. £25k lines in silver: dates, amounts, what counts as a line, and the matched scope

Date: 28/12/2026. Status: accepted. Builds on [ADR 0027](0027-spend-files-in-bronze-as-published.md) (bronze as published) and [ADR 0005](0005-design-corrections-from-phase-1-review.md) (matched scope for cash vs accruals), and keeps to [ADR 0007](0007-tagged-data-releases.md) (no £25k line-level data published). Decided in stage 3, chunk 3.

## Context
Bronze holds 5,214,207 rows from 2,726 files, each column as published. Turning them into spend lines meant answering questions the design docs didn't. I measured each one against the real rows on 28/12/2026:
- **Dates come in both orders.** Most files are day first, but about 60 are mostly month first (`03/16/2020`), some files mix the two, and two-digit years, Excel serial numbers, ISO dates, month names (`Monday, March 16, 2020`) and run-together digits (`17102024`) all appear. A plain `%d/%m/%Y` read `01/08/17` as the year 17.
- **Amounts aren't always numbers.** `£`, `œ`, `$` (MoJ, about 10,000 rows) and `€` (MoD) are display formats for pounds; negatives come as `(x)`, a leading minus or a trailing one; a bare `-` is an accounting zero; two Parole Board files have invoice references in the amount column.
- **Not every row is a payment.** 9,809 rows have no amount (Cabinet Office's `#` counter rows, Home Office April 2016's 1,324-row tail, nil returns). 434 rows are totals or control lines worth £30.8bn in all (DHSC July 2017 has a £9.95bn total row). Some real lines have no date: MoD's emergency manual payments, for instance.
- **Lines repeat across files.** IOPC publishes the year so far every month, so 4,896 rows (£334m) appear again in a later file of the same department.
- **The £25k threshold is per transaction.** DfT publishes every line over £500 and splits invoices across lines. 34% of DfT's lines (£632m) belong to transactions under £25,000.
- **Entities need mapping to OSCAR organisations** for the matched scope. Executive agencies sit inside their department's OSCAR organisation, and trading funds and companies (Crown Commercial Service, the UK Hydrographic Office since 2018) have none.

## Options
1. **One staging model** doing the mapping, parsing, classification and dedupe, as doc 04 first planned.
2. **Split by what each rule needs.** `stg_spend_line` does the row-level work (columns, dates, amounts). `int_spend_line` does the rules that look across rows or files: totals, repeats, the threshold, entity fallback and the organisation map.
3. **Drop the rows that aren't lines in staging.** It would be smaller, but nothing would count what was dropped or why.

## Decision
Option 2, with every bronze row kept and labelled.
- **Columns.** Bronze is unpivoted by name, each file takes its lowest-ranked alias per canonical column, and the cells are pivoted back. A test checks silver has every bronze row.
- **Dates.** A numeric date is read both ways. If only one reading falls within 31 days of the file's months, that one wins. Otherwise the file's majority order wins (the order more of its dates fit). A date after the file's months, or more than two years before them, is a typo and is null: `22/03/0223`, `30/07/04` in a July 2024 file, `04/01/1900`. IOPC's files go back 18 months, so two years keeps every real one. 81 lines (£13.8m) are left without a readable date.
- **Amounts.** These are parsed only when what's left after removing currency signs, commas, brackets and minus signs is a number. Brackets or a minus anywhere around the digits make the amount negative. Anything else is null.
- **Month.** The payment date's month. An undated line in a one-month file takes the file's month (257 lines). One in a multi-month file has none (11 MoD lines, £20.5m).
- **Line status.** `no amount`; `total row`, for a row with no date and either no supplier or at least 5% of the file's dated value; `in a later file`, for a line that matches a later file's copy on department, date, supplier, amount, transaction number, expense type and entity (the later file keeps it); and `line` otherwise. Identical lines within one file all stay, as they can be real repeat payments. Only `line` rows go on to `fct_spend_line`.
- **Threshold.** This is `is_25k_transaction`, a flag rather than a filter. A transaction is the lines sharing a transaction number in a file, or the line alone when there's none, and it counts when its total is £25,000 or more either way. The fact table and the "what gets bought in March" page will decide where to apply it.
- **Matched scope.** The `map_source_org` seed maps each department's entity spellings (182 rows, from a survey of every entity in the files) to the OSCAR organisation that holds them, effective-dated, with an optional GOV.UK page for files that don't name their entity (DExEU's December 2019 and January 2020 file). A blank entity takes its file's most common one. Agencies map to their department's organisation; bodies with no OSCAR organisation map to null and fall outside the matched scope: Cabinet Office £996m, HMRC £298m (RCDTS), MoD £191m (UKHO from 2018) and DfT £4m. A test fails on any line whose entity has no row, so a new spelling can't slip through unmapped.
- **K23** counts a month as covered when the department has a loaded file spanning it, nil returns included. The 98 MoJ nil returns that share bytes with a loaded file (ADR 0027) don't change it, as each of their months has another MoJ file.

## Consequences
- Every left-out row is labelled with the reason, so the data quality page can show what was dropped and how much it was worth.
- MoD and DfE March totals rebuilt from the raw files with a separate reader match silver to the penny: MoD March 2025 is 2,968 lines and £1,004,386,491.93, and DfE March 2024 is 23,884 lines and £7,454,229,686.55.
- K23 found a discovery bug on its first run. DWP's April to December 2016 page is titled "payments over £25,000", which the title filter didn't take. It's fixed and the 9 files are loaded. The one remaining gap, MoD March 2018, isn't on GOV.UK.
- DfT June 2020 has HS2's 214 rows (£243m) with the supplier in the transaction number column. They stay as they are, with the supplier blank, for chunk 4's supplier work to list.
- `dbt build` on the real data takes 61 s, up from 20 s. The process peaks at 7.8 GB, as DuckDB's 2 GB `memory_limit` covers its buffer pool, not everything the process uses; the rest of the build already peaked at 4.9 GB. CI builds only the synthetic fixture.
