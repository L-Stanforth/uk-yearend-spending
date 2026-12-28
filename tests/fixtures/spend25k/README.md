# £25k spend fixture

`synthetic_spend_over_25000_march_2020.csv` is a made-up £25k file: three lines from an invented department and invented suppliers. It copies the layout of real files (a title line and a blank line above the header, ` £ ` as the amount column, `£` saved in Windows-1252, trailing empty columns, a blank Entity column) but none of their rows. The real files name suppliers, some of them people, and ADR 0007 keeps £25k line-level data out of anything published, this repo included.

The fixture warehouse loads it so the `spend_line_raw` and `spend_reject` sources exist in CI. The loader's other layouts (UTF-8, lone CR line endings, XLSX saved as `.csv`, ODS, a file without a header row) are built in `tests/test_spend25k_load.py`.
