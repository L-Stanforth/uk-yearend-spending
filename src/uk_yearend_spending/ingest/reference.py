"""Load HM Treasury's PESA and Public Spending Statistics tables into bronze Parquet.

Each workbook holds one table per sheet, laid out for reading rather than loading: a
title in A1, the unit (£ million) above the table, a header row of financial years
(2021-22 ...) with outturn or plans beneath, then labelled rows of figures. A row with a
label and no figures starts a section, such as "Resource DEL by departmental group",
which keeps apart the two "Health and Social Care" rows of PESA Table 1.3. Footnotes are
label-only rows after the figures.

Every figure becomes one tidy record, its value kept as the text stored (a dash for nil
stays a dash), and the records are written by oscar1.load_records:

    reference_pesa_raw/<file_id>.parquet  table_id (the sheet name), table_title, unit,
                                          section, row_label exactly as published, fy,
                                          fy_status (outturn or plans), value
    rejects/<file_id>.parquet             empty: a figure the layout can't place stops
                                          the load instead
    source_file/<file_id>.parquet         manifest

The ONS public sector classification guide (K19) loads the same way, from its
"Organisation|Institutional Unit" sheet: one record per organisation, every column as
the text stored (dates as Excel serial numbers), as reference_pscg_raw.
"""

import re
import zipfile
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path
from xml.etree import ElementTree

from uk_yearend_spending.ingest.oscar1 import LoadResult, Records
from uk_yearend_spending.ingest.oscar2 import (
    _MAIN,
    _shared_strings,
    _sheet_parts,
    _sheet_rows,
    load_workbook,
)

PARSER_VERSION = "1"
SOURCE_ERA = "reference_pesa"
HEADER = [
    "table_id",
    "table_title",
    "unit",
    "section",
    "row_label",
    "fy",
    "fy_status",
    "value",
]

_FY = re.compile(r"\d{4}-\d{2}")

PSCG_ERA = "reference_pscg"
PSCG_PARSER_VERSION = "1"
PSCG_SHEET = "Organisation|Institutional Unit"
PSCG_HEADER = [
    "name",
    "sector_classification",
    "esa_2010_code",
    "classification_applies_from",
    "date_classified",
    "parent_company",
    "subsidiaries",
    "sponsoring_entity",
    "information",
    "additional_information",
    "previous_sector_classification",
    "previous_esa_2010_code",
    "previous_sponsoring_entity",
]


def table_records(table_id: str, rows: list[list[str]]) -> Iterator[list[str]]:
    """One record per figure in a sheet's table, in HEADER's order.

    Raises ValueError when the sheet has no row of financial years, no outturn or plans
    row beneath it, or a figure outside a year column or without a row label.
    """
    header_at = next(
        (i for i, row in enumerate(rows) if any(_FY.fullmatch(c) for c in row[1:])),
        None,
    )
    if header_at is None or header_at + 1 >= len(rows):
        raise ValueError(f"{table_id}: no row of financial years")
    years = {col: cell for col, cell in enumerate(rows[header_at]) if col and cell}
    statuses = rows[header_at + 1]
    if not all(
        _FY.fullmatch(fy) and col < len(statuses) and statuses[col]
        for col, fy in years.items()
    ):
        raise ValueError(f"{table_id}: expected a year and its status in every column")
    title = rows[0][0] if rows[0] else ""
    unit = next(
        (c.strip() for row in rows[1:header_at] for c in row if c.startswith("£")), ""
    )
    section = ""
    for row in rows[header_at + 2 :]:
        label = row[0] if row else ""
        figures = {col: cell for col, cell in enumerate(row) if col and cell.strip()}
        if not figures:
            if label.strip():
                section = label
            continue
        if not label.strip() or not figures.keys() <= years.keys():
            raise ValueError(f"{table_id}: figures outside the table in row {row}")
        for col, value in figures.items():
            yield [
                table_id,
                title,
                unit,
                section,
                label,
                years[col],
                statuses[col],
                value,
            ]


@contextmanager
def pesa_records(path: Path) -> Iterator[Records]:
    """The tidy records of every sheet in a PESA or Public Spending Statistics workbook."""
    with zipfile.ZipFile(path) as zf:
        workbook = ElementTree.fromstring(zf.read("xl/workbook.xml"))
        names = [sheet.get("name", "") for sheet in workbook.iter(f"{_MAIN}sheet")]
        shared = _shared_strings(zf)
        tables = []
        for name, part in zip(names, _sheet_parts(zf), strict=True):
            with zf.open(part) as f:
                tables.append((name, list(_sheet_rows(f, shared))))

    def records() -> Records:
        yield HEADER, "|".join(HEADER)
        for name, rows in tables:
            for fields in table_records(name, rows):
                yield fields, "|".join(fields)

    yield records()


def load_reference_pesa(
    path: Path, bronze_dir: Path, source_url: str
) -> list[LoadResult]:
    """Load one PESA or Public Spending Statistics workbook into bronze as reference_pesa_raw."""
    return load_workbook(
        path,
        bronze_dir,
        source_url,
        era=SOURCE_ERA,
        parser_version=PARSER_VERSION,
        records=pesa_records,
    )


def pscg_rows(rows: list[list[str]]) -> Iterator[list[str]]:
    """One record per organisation below the guide's header row, in PSCG_HEADER's order.

    Raises ValueError when the header row is missing or its columns have changed, so a
    new layout stops the load rather than shifting the sectors.
    """
    header_at = next((i for i, row in enumerate(rows) if row[:1] == ["Name"]), None)
    header = (
        [re.sub(r"[^a-z0-9]+", "_", c.strip().lower()) for c in rows[header_at]]
        if header_at is not None
        else []
    )
    if header[: len(PSCG_HEADER)] != PSCG_HEADER or any(header[len(PSCG_HEADER) :]):
        raise ValueError(f"{PSCG_SHEET}: expected the header {PSCG_HEADER}")
    for row in rows[header_at + 1 :]:
        if row and row[0].strip():
            yield (row + [""] * len(PSCG_HEADER))[: len(PSCG_HEADER)]


@contextmanager
def pscg_records(path: Path) -> Iterator[Records]:
    """The organisations on the ONS guide's institutional units sheet."""
    with zipfile.ZipFile(path) as zf:
        workbook = ElementTree.fromstring(zf.read("xl/workbook.xml"))
        names = [sheet.get("name", "") for sheet in workbook.iter(f"{_MAIN}sheet")]
        part = dict(zip(names, _sheet_parts(zf), strict=True))[PSCG_SHEET]
        with zf.open(part) as f:
            rows = list(_sheet_rows(f, _shared_strings(zf)))

    def records() -> Records:
        yield PSCG_HEADER, "|".join(PSCG_HEADER)
        for fields in pscg_rows(rows):
            yield fields, "|".join(fields)

    yield records()


def load_reference_pscg(
    path: Path, bronze_dir: Path, source_url: str
) -> list[LoadResult]:
    """Load one edition of the ONS public sector classification guide into bronze."""
    return load_workbook(
        path,
        bronze_dir,
        source_url,
        era=PSCG_ERA,
        parser_version=PSCG_PARSER_VERSION,
        records=pscg_records,
    )
