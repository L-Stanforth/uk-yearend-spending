"""Build the trimmed K24 test fixtures: the PSS November 2026 workbook and one OSCAR annual file.

The PSS fixture keeps every sheet, the shared strings and the workbook parts byte for byte,
and leaves out the parts the reader never opens (document properties, custom XML, printer
settings). The annual fixture keeps the header and, from the 2025-26 file, every row of
MHCLG's local government PESA group and the Home Office's DEL income rows coded neither
resource nor capital, written as inline strings.
A fixed timestamp keeps both zips byte-identical between runs.

    uv run python scripts/trim_k24_fixtures.py
"""

import argparse
import logging
import zipfile
from pathlib import Path
from xml.sax.saxutils import escape

from uk_yearend_spending.ingest.oscar2 import _xlsx_records

PSS_SOURCE = Path(
    "data/landing/reference_pesa_2025-26_2026-11/PSS_Nov_2026_Budgets.xlsx"
)
PSS_TARGET = Path("tests/fixtures/reference/PSS_Nov_2026_Budgets_trimmed.xlsx")
ANNUAL_SOURCE = Path(
    "data/landing/oscar2_annual_2025-26_2026-11/OSCAR_Annual_Data_2025-26__Outturn_.xlsx"
)
ANNUAL_TARGET = Path("tests/fixtures/oscar2/OSCAR_Annual_Data_2025-26_trimmed.xlsx")
UNREAD_PARTS = ("customXml/", "docMetadata/", "docProps/", "xl/printerSettings/")
FIXED_TIME = (1980, 1, 1, 0, 0, 0)

NS = "http://schemas.openxmlformats.org/spreadsheetml/2006/main"
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"
PKG = "http://schemas.openxmlformats.org/package/2006/relationships"
CONTENT_TYPES = (
    '<Types xmlns="http://schemas.openxmlformats.org/package/2006/content-types">'
    '<Default Extension="rels" ContentType="application/vnd.openxmlformats-package.relationships+xml"/>'
    '<Default Extension="xml" ContentType="application/xml"/>'
    '<Override PartName="/xl/workbook.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.sheet.main+xml"/>'
    '<Override PartName="/xl/worksheets/sheet1.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
    '<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>'
    "</Types>"
)

log = logging.getLogger(__name__)


def is_kept(row: dict[str, str]) -> bool:
    """Whether an annual row belongs in the fixture."""
    return row["PESA_GROUP_CODE"] == "PESA_LGV" or (
        row["DEPARTMENT_GROUP_CODE"] == "HOF034.GROUP"
        and row["CONTROL_BUDGET_L1_LONG_NAME"] == "DEL"
        and row["ECONOMIC_BUDGET_CODE"] == "n/a"
    )


def column_letters(index: int) -> str:
    """Excel column letters for a zero-based index: 0 is A, 26 is AA."""
    letters = ""
    index += 1
    while index:
        index, remainder = divmod(index - 1, 26)
        letters = chr(65 + remainder) + letters
    return letters


def sheet_xml(rows: list[list[str]]) -> str:
    """A worksheet with every non-empty cell as an inline string."""
    body = "".join(
        f'<row r="{r}">'
        + "".join(
            f'<c r="{column_letters(c)}{r}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'
            for c, value in enumerate(row)
            if value
        )
        + "</row>"
        for r, row in enumerate(rows, start=1)
    )
    return f'<worksheet xmlns="{NS}"><sheetData>{body}</sheetData></worksheet>'


def write(out: zipfile.ZipFile, name: str, data: bytes | str) -> None:
    info = zipfile.ZipInfo(name, date_time=FIXED_TIME)
    info.compress_type = zipfile.ZIP_DEFLATED
    out.writestr(info, data)


def trim_pss(source: Path, target: Path) -> None:
    """Copy source to target without the parts the reader never opens."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source) as zf, zipfile.ZipFile(target, "w") as out:
        for member in zf.infolist():
            if not member.filename.startswith(UNREAD_PARTS):
                write(out, member.filename, zf.read(member))
    log.info("Wrote %s, %d bytes", target, target.stat().st_size)


def trim_annual(source: Path, target: Path) -> None:
    """Write target with the header and the kept rows of source's data sheet."""
    with _xlsx_records(source) as records:
        header, _ = next(records)
        rows = [header] + [
            fields
            for fields, _ in records
            if is_kept(dict(zip(header, fields, strict=True)))
        ]
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(target, "w") as out:
        write(out, "[Content_Types].xml", CONTENT_TYPES)
        write(
            out,
            "_rels/.rels",
            f'<Relationships xmlns="{PKG}"><Relationship Id="rId1" '
            f'Type="{REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        )
        # The source has an empty second sheet, which the loader checks for
        write(
            out,
            "xl/workbook.xml",
            f'<workbook xmlns="{NS}" xmlns:r="{REL}"><sheets>'
            '<sheet name="Transparency_report_BUD_REPORTI" sheetId="1" r:id="rId1"/>'
            '<sheet name="Sheet1" sheetId="2" r:id="rId2"/></sheets></workbook>',
        )
        write(
            out,
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{PKG}">'
            + "".join(
                f'<Relationship Id="rId{i}" Type="{REL}/worksheet" '
                f'Target="worksheets/sheet{i}.xml"/>'
                for i in (1, 2)
            )
            + "</Relationships>",
        )
        write(out, "xl/worksheets/sheet1.xml", sheet_xml(rows))
        write(out, "xl/worksheets/sheet2.xml", sheet_xml([]))
    log.info(
        "Wrote %s: %d rows, %d bytes", target, len(rows) - 1, target.stat().st_size
    )


def main() -> None:
    """Write both fixtures."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--pss-source", type=Path, default=PSS_SOURCE)
    parser.add_argument("--pss-target", type=Path, default=PSS_TARGET)
    parser.add_argument("--annual-source", type=Path, default=ANNUAL_SOURCE)
    parser.add_argument("--annual-target", type=Path, default=ANNUAL_TARGET)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    trim_pss(args.pss_source, args.pss_target)
    trim_annual(args.annual_source, args.annual_target)


if __name__ == "__main__":
    main()
