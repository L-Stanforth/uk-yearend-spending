"""Build the trimmed K19 test fixtures: the ONS public sector classification guide and a GOV.UK
organisations snapshot.

The guide fixture keeps the institutional units sheet's notes, header and the rows for KEPT_BODIES,
written as inline strings in a workbook with only that sheet; the snapshot keeps the same bodies.
Between them they cover a disbanded body, a reclassified one, a closed body the guide marks private,
a public corporation and local government. A fixed timestamp keeps the zip byte-identical between runs.

    uv run python scripts/trim_k19_fixtures.py
"""

import json
import logging
import zipfile
from pathlib import Path
from xml.etree import ElementTree

from trim_k24_fixtures import CONTENT_TYPES, NS, PKG, REL, sheet_xml, write

from uk_yearend_spending.ingest.oscar2 import (
    _MAIN,
    _shared_strings,
    _sheet_parts,
    _sheet_rows,
)
from uk_yearend_spending.ingest.reference import PSCG_SHEET

PSCG_SOURCE = Path("data/landing/reference_pscg_2026-27_2026-12/pscgdec2026.xlsx")
PSCG_TARGET = Path("tests/fixtures/reference/pscgdec2026_trimmed.xlsx")
ORG_SOURCE = Path("data/landing/reference_govuk_org/organisations_2026-12-28.json")
ORG_TARGET = Path("tests/fixtures/reference/govuk_organisations_trimmed.json")
KEPT_BODIES = {
    "Department for Transport",
    "Education Funding Agency",
    "The Royal Bank of Scotland plc",
    "Public Health England",
    "NHS Blood and Transplant",
    "Kent County Council",
}
KEPT_SLUGS = {
    "department-for-transport",
    "education-funding-agency",
    "public-health-england",
}

log = logging.getLogger(__name__)


def trim_pscg(source: Path, target: Path) -> None:
    """Write target with the notes, the header and the kept organisations of source."""
    with zipfile.ZipFile(source) as zf:
        workbook = ElementTree.fromstring(zf.read("xl/workbook.xml"))
        names = [sheet.get("name", "") for sheet in workbook.iter(f"{_MAIN}sheet")]
        part = dict(zip(names, _sheet_parts(zf), strict=True))[PSCG_SHEET]
        with zf.open(part) as f:
            rows = list(_sheet_rows(f, _shared_strings(zf)))
    header_at = next(i for i, row in enumerate(rows) if row[:1] == ["Name"])
    kept = rows[: header_at + 1] + [
        row
        for row in rows[header_at + 1 :]
        if row[:1] and row[0].strip() in KEPT_BODIES
    ]
    with zipfile.ZipFile(target, "w") as out:
        write(
            out,
            "[Content_Types].xml",
            CONTENT_TYPES.replace(
                '<Override PartName="/xl/worksheets/sheet2.xml" ContentType="application/vnd.openxmlformats-officedocument.spreadsheetml.worksheet+xml"/>',
                "",
            ),
        )
        write(
            out,
            "_rels/.rels",
            f'<Relationships xmlns="{PKG}"><Relationship Id="rId1" '
            f'Type="{REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        )
        write(
            out,
            "xl/workbook.xml",
            f'<workbook xmlns="{NS}" xmlns:r="{REL}"><sheets>'
            f'<sheet name="{PSCG_SHEET}" sheetId="1" r:id="rId1"/></sheets></workbook>',
        )
        write(
            out,
            "xl/_rels/workbook.xml.rels",
            f'<Relationships xmlns="{PKG}"><Relationship Id="rId1" '
            f'Type="{REL}/worksheet" Target="worksheets/sheet1.xml"/></Relationships>',
        )
        write(out, "xl/worksheets/sheet1.xml", sheet_xml(kept))
    log.info("Wrote %s: %d organisations", target, len(kept) - header_at - 1)


def trim_organisations(source: Path, target: Path) -> None:
    """Write target with the kept organisations of a snapshot."""
    rows = [row for row in json.loads(source.read_text()) if row["slug"] in KEPT_SLUGS]
    target.write_text(json.dumps(rows, ensure_ascii=False, indent=0) + "\n")
    log.info("Wrote %s: %d organisations", target, len(rows))


if __name__ == "__main__":
    logging.basicConfig(level=logging.INFO, format="%(message)s")
    trim_pscg(PSCG_SOURCE, PSCG_TARGET)
    trim_organisations(ORG_SOURCE, ORG_TARGET)
