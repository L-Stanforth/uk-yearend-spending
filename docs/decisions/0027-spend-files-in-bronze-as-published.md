# 0027. £25k files in bronze as published, mapped in silver

Date: 28/12/2026. Status: accepted. Builds on [ADR 0004](0004-tooling-and-semantic-layer.md) (bronze as text), amends [ADR 0011](0011-streaming-xlsx-reader.md) (python-calamine) and keeps to [ADR 0007](0007-tagged-data-releases.md) (no £25k line-level data published). Decided in stage 3, chunk 2.

## Context
The 2,815 £25k files from the 10 departments don't share a layout. I measured every one on 28/12/2026:
- 177 different header names after tidying (lower case, underscores as spaces, spaces collapsed), such as `amount`, ` £ `, `œ` (a £ saved in a DOS code page and read as Windows-1252), `transparency invoice amount` and `invoice paid date`.
- 93 files with title lines above the header, between 1 and 7 rows down. One file (Cabinet Office, January 2024) has no header row at all.
- 1,966 files in Windows-1252, 779 in UTF-8, 2 with bytes Windows-1252 leaves undefined, 68 spreadsheets. One spreadsheet is an XLSX saved as `.csv` (HM Treasury, May 2019), and one has a sheet per month (CICA, October 2016).
- 14 CSVs end some lines with a lone CR, and some descriptions hold line breaks.

The plan was to map each header to canonical columns in the loader and pack unknown columns into an `extra_columns` field.

## Options
1. **Map at ingest, in Python.** Bronze is narrow and tidy. But bronze no longer matches the files, and every alias fix means reloading all 2,815 files.
2. **Keep each file as published and map in silver.** Bronze has one column per source column under its tidied name, and the dbt seed `spend25k_header_aliases` maps the names to canonical columns in `stg_spend_line`. Bronze is wide (each file fills only its own columns).

## Decision
Option 2.
- **Bronze.** `ingest.spend25k_load` writes each file through `oscar1.load_records`, every column as text, plus `sheet`. An unnamed column that no row uses is left out wherever it sits (HM Treasury's July 2019 file has a stray label in Excel's last column, 16,383 columns in, which ran DuckDB out of memory); one a row uses is `column N`, and a repeated name gets ` 2`. A workbook's columns are those of all its sheets (CICA's October 2016 sheet has no supplier postcode). Blank rows and the lines above the header aren't records. In a CSV, a row with values beyond the header is a reject (K27), as it usually means an unquoted comma, and so is a row that stops before the header's last name, half of a row split by a line break outside quotes. No real file has either. A spreadsheet can't split a row wrongly, so there a value beyond the header is an unnamed column: MoD's March 2025 file has 108 rows with an unlabelled number after `Total`, and dropping them would lose £1m to £4m March payments.
- **Repeated files.** Bronze is keyed by the file's sha256, so a file whose bytes match one already loaded isn't loaded again. 98 files are like this, all MoJ arm's-length bodies reusing one nil return across months. The manifest (`sources/spend25k.csv`) keeps every URL, so coverage by body and month comes from there, not from bronze. If the URL that loaded a shared file is later re-published, its old file is removed, and the next load puts it back for the other URL.
- **Header row.** The first of the top 25 rows that holds three names the seed knows, one of them an amount. A sheet with rows and no header row stops the load. The Cabinet Office January 2024 file borrows the header of the months either side, from `sources/spend25k_missing_headers.csv`.
- **Formats.** A file's format comes from its first bytes. CSV decodes as UTF-8, else Windows-1252, else Latin-1. XLSX uses the streaming reader from ADR 0011, and ODS uses the same standard-library approach: python-calamine was never added and isn't needed. Spreadsheet cells keep their stored value (an ODS date as an ISO date, an XLSX date as an Excel serial number). Silver parses both.
- **Precedence.** `alias_rank` orders the names that can stand for one column, and the lowest rank in a file wins. I checked each choice against the rows: YJB's `amount` (as paid) over its `distribution line amount` (net of VAT), and MoD's `total amount` over `total invoice value` (the whole invoice).
- **Never published.** £25k lines name suppliers, some of them people, so they go to `spend_line_raw` and `spend_reject`, which the release allowlist marks `never`. Their rejects don't go into OSCAR's `rejects` table, which is published. The test fixture is synthetic, in a real layout: real rows in a public repo would publish them too.

## Consequences
- An alias fix is a seed edit and a `dbt build`, with no reload.
- Bronze matches the files column for column, so a figure in silver can be traced back to its file, sheet and data row (`row_number` counts data rows, not source lines).
- `stg_spend_line` (chunk 3) needs a test that every file maps a date, a supplier and an amount. DWP's files have no entity column, so silver takes the entity from the department.
- A new layout that the seed doesn't recognise stops the load and names the file, rather than loading it wrongly.
- Building this showed that the shared batch reader auto-detected the line ending, so a CR inside a field split the row. It now reads `\n` only, for every loader.
- Checking for a re-published version reads every manifest, 0.14 s at 2,800 files, so a rerun that loads nothing new takes 7.5 minutes (measured), not 20 seconds. That's acceptable for a hand-run monthly load; a single manifest index would fix it if reruns become routine.
