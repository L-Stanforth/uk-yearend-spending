# 0011. Streaming reader for the OSCAR II XLSX files

Date: 22/12/2026. Status: accepted. Amends [ADR 0004](0004-tooling-and-semantic-layer.md) D3 for the OSCAR II in-year XLSX files only.

## Context
ADR 0004 D3 chose `python-calamine` to read XLS, XLSX and ODS files. From 2024-25, HM Treasury publishes each in-year (monthly forecast outturn) return as its own XLSX file: 25–60 MB compressed, up to about 158,000 rows × 91 columns, every cell written. calamine reads a whole sheet into memory before returning any rows. Measured on the 2025-26 files, one load peaked at 0.82–1.67 GB, with R13 at 1.67 GB. The files grow each month, so later returns would only get closer to the memory a laptop or a CI runner can spare.

An XLSX file is a zip of XML parts. The data sheet can be streamed row by row with the standard library (`zipfile` plus `xml.etree.ElementTree.iterparse`), resolving shared strings as it goes.

## Options considered
- **A. Keep calamine.** One well-tested library, about twice as fast (4–9 s a file against 7–17 s), but memory grows with the file.
- **B. openpyxl in read-only mode.** Streams, but adds a dependency for something the standard library already does.
- **C. A small streaming reader on the standard library** (chosen).

## Decision
Read the OSCAR II XLSX files with a streaming reader built on `zipfile` and `ElementTree.iterparse` (`src/uk_yearend_spending/ingest/oscar2.py`). Every cell stays as the text stored in the file. `python-calamine` stays approved for the XLS and ODS files of later stages, which are small.

## Consequences
- Peak memory per load is about 380 MB, and almost all of that is DuckDB writing Parquet; the reader itself measured 42 MB.
- Checked against calamine on all 13 files for 2025-26 (1,738,801 rows): every cell matches, except 44,985 amounts where calamine prints the float (`13260.835`) and the file stores `13260.834999999999`. They're equal as numbers, and the streaming reader keeps the stored text, which suits a bronze layer that keeps source values as text.
- More code to own: shared strings, gaps in rows and padding short rows are handled and tested. Dates would stay as Excel serial numbers; none of the in-year files has a date cell today.
- Loads are slower (about 15 s a file), which doesn't matter for a monthly or annual batch.
