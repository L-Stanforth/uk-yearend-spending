"""Load a department's £25k spend file into bronze Parquet, every column as published.

The files come as CSV (UTF-8, Windows-1252 and now and then Latin-1), XLSX and ODS,
some with title lines above the header, and their headers vary (ADR 0027). Each file is
kept as published: the sheet a row came from, then one bronze column per source column,
named by column_name (lower case, underscores as spaces, spaces collapsed). The dbt seed
spend25k_header_aliases maps those names to the canonical columns in silver. It also
finds the header row here: the first of the top 25 rows that holds three names it
knows, one of them an amount. A file published without a header row borrows one from
sources/spend25k_missing_headers.csv.

A file's format comes from its first bytes, not its name: HM Treasury published one
XLSX as .csv. XLSX and ODS are read with the standard library, keeping each cell's
stored value (a number as stored, an ODS date as an ISO date, an XLSX date as an
Excel serial number). Blank rows and the lines above the header aren't records.

£25k lines name suppliers, some of them people, so the lines and their rejects go to
their own tables, which are never published (ADR 0007). The manifest names no supplier
and is published. All are written by oscar1.load_records:

    spend_line_raw/<file_id>.parquet  every data row as text, plus file_id, row_number
                                      and sheet ("" for a CSV)
    spend_reject/<file_id>.parquet    CSV rows with values beyond the header's columns, or
                                      that stop before its last name
    source_file/<file_id>.parquet     manifest
"""

import argparse
import csv
import io
import itertools
import logging
import zipfile
from collections import Counter
from collections.abc import Iterator
from contextlib import contextmanager
from functools import partial
from pathlib import Path
from xml.etree import ElementTree

from uk_yearend_spending.ingest.oscar1 import DEFAULT_BRONZE_DIR, LoadResult, Records
from uk_yearend_spending.ingest.oscar2 import (
    _MAIN,
    _shared_strings,
    _sheet_parts,
    _sheet_rows,
    load_workbook,
)

PARSER_VERSION = "1"
SOURCE_ERA = "spend_line"
ALIASES = Path("dbt/seeds/spend25k_header_aliases.csv")
MISSING_HEADERS = Path("sources/spend25k_missing_headers.csv")
HEADER_SEARCH_ROWS = 25
# Latin-1 decodes any byte, so it takes the few files with bytes Windows-1252 leaves undefined.
ENCODINGS = ("utf-8-sig", "cp1252", "latin-1")

_TABLE = "{urn:oasis:names:tc:opendocument:xmlns:table:1.0}"
_TEXT = "{urn:oasis:names:tc:opendocument:xmlns:text:1.0}"
_OFFICE = "{urn:oasis:names:tc:opendocument:xmlns:office:1.0}"
# The attribute holding an ODS cell's stored value, by value type; text cells have none.
_ODS_VALUE = {
    "float": "value",
    "currency": "value",
    "percentage": "value",
    "date": "date-value",
    "time": "time-value",
    "boolean": "boolean-value",
}

log = logging.getLogger(__name__)

# A sheet's rows as (cells, raw text), the raw text kept for a reject.
Rows = Iterator[tuple[list[str], str]]


def column_name(cell: str) -> str:
    """A header cell as a bronze column name: " Expense_Type " is "expense type"."""
    cell = cell.removeprefix("\ufeff").removeprefix("ï»¿")
    return " ".join(cell.replace("_", " ").split()).strip("'").strip().lower()


def read_aliases(path: Path) -> dict[str, str]:
    """The seed's header names, each with the canonical column it maps to."""
    with path.open(newline="", encoding="utf-8") as f:
        return {row["alias"]: row["canonical_column"] for row in csv.DictReader(f)}


def is_header(cells: list[str], aliases: dict[str, str]) -> bool:
    """True for a row holding three header names the seed knows, one an amount."""
    known = [aliases[name] for name in map(column_name, cells) if name in aliases]
    return len(known) >= 3 and "amount" in known


def header_columns(
    cells: list[str], rows: list[list[str]]
) -> tuple[list[int], list[str]]:
    """The header's columns to keep, by position, and their bronze names.

    An unnamed column that no row uses is left out, wherever it sits: HM Treasury's
    July 2019 file has a stray label in Excel's last column, 16,383 columns in. An
    unnamed column a row uses is "column N", and a repeated name gets " 2". rows are
    the sheet's data rows; one not as wide as the header (a reject) is ignored.
    """
    names = [column_name(cell) for cell in cells]
    used = {
        i
        for row in rows
        if len(row) == len(names)
        for i, cell in enumerate(row)
        if cell.strip()
    }
    seen: Counter[str] = Counter()
    keep, columns = [], []
    for i, name in enumerate(names):
        if not name and i not in used:
            continue
        name = name or f"column {i + 1}"
        seen[name] += 1
        keep.append(i)
        columns.append(name if seen[name] == 1 else f"{name} {seen[name]}")
    return keep, columns


def decode(data: bytes) -> str:
    """The file's text in the first of ENCODINGS that decodes every byte."""
    for encoding in ENCODINGS:
        try:
            return data.decode(encoding)
        except UnicodeDecodeError:
            continue
    raise AssertionError("Latin-1 decodes every byte")


def csv_rows(data: bytes) -> Rows:
    """A CSV's records with their source text. A lone CR ends a line, as in old files."""
    consumed: list[str] = []

    def lines() -> Iterator[str]:
        for line in io.StringIO(decode(data), newline=""):
            consumed.append(line)
            yield line

    for fields in csv.reader(lines()):
        yield fields, "".join(consumed)
        consumed.clear()


def _xlsx_sheets(zf: zipfile.ZipFile) -> Iterator[tuple[str, Rows]]:
    workbook = ElementTree.fromstring(zf.read("xl/workbook.xml"))
    names = [sheet.get("name", "") for sheet in workbook.iter(f"{_MAIN}sheet")]
    shared = _shared_strings(zf)
    for name, part in zip(names, _sheet_parts(zf), strict=True):
        with zf.open(part) as f:
            # A sheet row has no source line, so a reject keeps its cells joined by pipes.
            yield name, ((row, "|".join(row)) for row in _sheet_rows(f, shared))


def _ods_text(cell: ElementTree.Element) -> str:
    paragraphs = []
    for paragraph in cell.iter(f"{_TEXT}p"):
        parts = [paragraph.text or ""]
        for child in paragraph:
            if child.tag == f"{_TEXT}s":
                parts.append(" " * int(child.get(f"{_TEXT}c", "1")))
            elif child.tag == f"{_TEXT}tab":
                parts.append("\t")
            elif child.tag == f"{_TEXT}line-break":
                parts.append("\n")
            else:
                parts.append("".join(child.itertext()))
            parts.append(child.tail or "")
        paragraphs.append("".join(parts))
    return "\n".join(paragraphs)


def _ods_rows(table: ElementTree.Element) -> Rows:
    for row in table.iter(f"{_TABLE}table-row"):
        cells = []
        for cell in row:
            if cell.tag not in (f"{_TABLE}table-cell", f"{_TABLE}covered-table-cell"):
                continue
            kind = cell.get(f"{_OFFICE}value-type", "")
            value = (
                cell.get(f"{_OFFICE}{_ODS_VALUE[kind]}", "")
                if kind in _ODS_VALUE
                else _ods_text(cell)
            )
            cells.append(
                (value, int(cell.get(f"{_TABLE}number-columns-repeated", "1")))
            )
        # Trailing empty cells are often one cell repeated to the sheet's last column.
        while cells and not cells[-1][0]:
            cells.pop()
        values = [value for value, repeat in cells for _ in range(repeat)]
        # So is a blank row repeated to the last row; it reads as one blank row.
        repeat = int(row.get(f"{_TABLE}number-rows-repeated", "1")) if values else 1
        for _ in range(repeat):
            yield values, "|".join(values)


def _ods_sheets(zf: zipfile.ZipFile) -> Iterator[tuple[str, Rows]]:
    with zf.open("content.xml") as f:
        root = ElementTree.parse(f).getroot()
    for table in root.iter(f"{_TABLE}table"):
        yield table.get(f"{_TABLE}name", ""), _ods_rows(table)


def sheets(path: Path) -> Iterator[tuple[str, Rows]]:
    """Each sheet's name and rows; a CSV is one sheet named ""."""
    with path.open("rb") as f:
        is_zip = f.read(4) == b"PK\x03\x04"
    if not is_zip:
        yield "", csv_rows(path.read_bytes())
        return
    with zipfile.ZipFile(path) as zf:
        names = set(zf.namelist())
        if "xl/workbook.xml" in names:
            yield from _xlsx_sheets(zf)
        elif "content.xml" in names:
            yield from _ods_sheets(zf)
        else:
            raise ValueError(f"{path.name}: a zip that is neither XLSX nor ODS")


def _data_rows(rows: Rows, width: int, shortest: int = 0) -> Rows:
    for cells, raw_text in rows:
        if not any(cell.strip() for cell in cells):
            continue
        if len(cells) >= shortest and not any(cell.strip() for cell in cells[width:]):
            cells = cells[:width] + [""] * (width - len(cells))
        yield cells, raw_text


@contextmanager
def spend_records(
    path: Path, aliases: dict[str, str], header: list[str] | None = None
) -> Iterator[Records]:
    """The file's header, then every data row, each led by its sheet's name.

    header, when given, is the file's missing header row: every row is then data. A
    workbook's columns are those of all its sheets, in the order first seen, and a
    column a sheet doesn't have is empty in its rows (CICA's October 2016 sheet has no
    supplier postcode). Raises ValueError for a sheet with rows but no header row, or
    a file with no data at all.
    """

    def records() -> Records:
        tables = []
        for name, rows in sheets(path):
            top = list(itertools.islice(rows, HEADER_SEARCH_ROWS))
            if not any(cell.strip() for cells, _ in top for cell in cells):
                continue
            if header:
                cells, body = header, itertools.chain(top, rows)
            else:
                at = next(
                    (i for i, (row, _) in enumerate(top) if is_header(row, aliases)),
                    None,
                )
                if at is None:
                    raise ValueError(
                        f"{path.name} {name!r}: no header row in the first "
                        f"{HEADER_SEARCH_ROWS} rows"
                    )
                cells, body = top[at][0], itertools.chain(top[at + 1 :], rows)
            # A CSV row that stops before the header's last name is half of a row split
            # by a line break outside quotes (none in the real files): a reject.
            named = 0 if name else max(i + 1 for i, c in enumerate(cells) if c.strip())
            data = list(_data_rows(body, len(cells), named))
            if name:
                # A spreadsheet can't mis-split a row, so a value beyond its header is
                # in an unnamed column (108 rows of MoD's March 2025 file), not a reject.
                used = max((len(row) for row, _ in data), default=0)
                cells = cells + [""] * (used - len(cells))
                data = list(_data_rows(data, len(cells)))
            keep, names = header_columns(cells, [row for row, _ in data])
            tables.append((name, len(cells), keep, names, data))
        if not tables:
            raise ValueError(f"{path.name}: no rows")
        columns = list(dict.fromkeys(n for *_, names, _ in tables for n in names))
        yield ["sheet", *columns], ""
        for name, width, keep, names, data in tables:
            place = {n: i for i, n in zip(keep, names, strict=True)}
            for row, raw_text in data:
                # A CSV row longer or shorter than its header keeps its length: a reject.
                if len(row) == width:
                    row = [row[place[c]] if c in place else "" for c in columns]
                elif len(row) == len(columns):
                    row = [*row, ""]  # so a reject can't fit the kept columns by chance
                yield [name, *row], raw_text

    yield records()


def missing_header(source_url: str) -> list[str] | None:
    """The header row lent to a file published without one, if it's listed."""
    with MISSING_HEADERS.open(newline="", encoding="utf-8") as f:
        return next(
            (
                row["header"].split("|")
                for row in csv.DictReader(f)
                if row["url"] == source_url
            ),
            None,
        )


def load_spend25k(path: Path, bronze_dir: Path, source_url: str) -> list[LoadResult]:
    """Load one £25k file into bronze as spend_line_raw, keyed by its bytes' sha256.

    Idempotent: a file already in bronze at this parser version is skipped.
    """
    records = partial(
        spend_records,
        aliases=read_aliases(ALIASES),
        header=missing_header(source_url),
    )
    return load_workbook(
        path,
        bronze_dir,
        source_url,
        era=SOURCE_ERA,
        parser_version=PARSER_VERSION,
        records=records,
    )


def main(argv: list[str] | None = None) -> None:
    """Command-line entry point: load one £25k file into bronze."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", type=Path, help="£25k file (CSV, XLSX or ODS)")
    parser.add_argument("--source-url", required=True, help="URL the file came from")
    parser.add_argument("--bronze-dir", type=Path, default=DEFAULT_BRONZE_DIR)
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    load_spend25k(args.path, args.bronze_dir, args.source_url)


if __name__ == "__main__":
    main()
