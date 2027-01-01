"""Load HM Treasury's in-year returns (monthly forecast outturn) into bronze Parquet.

Every return has the same 91 columns as an OSCAR I extract, but its return number is
only in its file name. They come in two shapes:

    a zip with one comma-delimited cp1252 CSV per return, e.g. MFO-R12-2021-22.csv
    one XLSX per return, rows on its first sheet, e.g. MFO_R12_25-26.xlsx

The XLSX sheet XML is streamed with the standard library, keeping each cell's text
exactly as stored. calamine holds the whole sheet in memory, and loading the 56 MB
2025-26 R13 file with it peaked at 1.7 GB; streamed, the load peaks at 0.4 GB.

Each CSV member or XLSX file is one bronze file, written by oscar1.load_records with
the same guarantees and keyed by the sha256 of its bytes:

    oscar2_inyear_raw/<file_id>.parquet  every row as text, plus file_id, return_code
                                         and row_number
    rejects/<file_id>.parquet            rows whose field count doesn't match the header
    source_file/<file_id>.parquet        manifest, with the return code as return_label

The annual Outturn files (one XLSX per year from the November releases, e.g.
OSCAR_Annual_Data_2024-25.xlsx) have the same 91 columns, version Outturn and month P00
only. load_annual reads them the same way into oscar2_annual_raw, without a return code.
"""

import argparse
import hashlib
import itertools
import logging
import re
import zipfile
from collections.abc import Callable, Iterator
from contextlib import AbstractContextManager, contextmanager
from pathlib import Path
from typing import IO
from xml.etree import ElementTree

from uk_yearend_spending.ingest.oscar1 import (
    DEFAULT_BRONZE_DIR,
    LoadResult,
    Records,
    load_records,
    member_records,
    remove_superseded,
)

PARSER_VERSION = "1"
SOURCE_ERA = "oscar2_inyear"
ANNUAL_ERA = "oscar2_annual"

_RETURN_CODE = re.compile(r"MFO[-_](R(?:0[0-9]|1[0-3]))[-_]")
_MAIN = "{http://schemas.openxmlformats.org/spreadsheetml/2006/main}"
_REL_ID = "{http://schemas.openxmlformats.org/officeDocument/2006/relationships}id"
_REL = "{http://schemas.openxmlformats.org/package/2006/relationships}Relationship"


def return_code(file_name: str) -> str:
    """The return code, R00 to R13, in an in-year file name.

    MFO_R09_25-26.xlsx gives R09. Anything else raises ValueError, so a renamed or
    unexpected file stops the load instead of landing without a return number.
    """
    match = _RETURN_CODE.match(file_name)
    if not match:
        raise ValueError(f"No return code R00-R13 in file name {file_name!r}")
    return match.group(1)


def _sheet_parts(zf: zipfile.ZipFile) -> dict[str, str]:
    """The workbook's worksheet part names by sheet name, in sheet order."""
    rels = ElementTree.fromstring(zf.read("xl/_rels/workbook.xml.rels"))
    targets = {rel.get("Id"): rel.get("Target", "") for rel in rels.iter(_REL)}
    workbook = ElementTree.fromstring(zf.read("xl/workbook.xml"))
    parts = {
        sheet.get("name", ""): targets[sheet.get(_REL_ID)]
        for sheet in workbook.iter(f"{_MAIN}sheet")
    }
    # A target is relative to xl/ unless it starts with a slash.
    return {n: t[1:] if t.startswith("/") else f"xl/{t}" for n, t in parts.items()}


def _text(element: ElementTree.Element) -> str:
    # A plain string has one <t>; rich text has one per run.
    return "".join(t.text or "" for t in element.iter(f"{_MAIN}t"))


def _shared_strings(zf: zipfile.ZipFile) -> list[str]:
    if "xl/sharedStrings.xml" not in zf.namelist():
        return []
    strings = []
    with zf.open("xl/sharedStrings.xml") as f:
        for _, element in ElementTree.iterparse(f):
            if element.tag == f"{_MAIN}si":
                strings.append(_text(element))
                element.clear()
    return strings


def _column(ref: str) -> int:
    """The zero-based column of a cell reference: A1 is 0, AB7 is 27."""
    number = 0
    for letter in ref.rstrip("0123456789"):
        number = number * 26 + ord(letter) - ord("A") + 1
    return number - 1


def _sheet_rows(stream: IO[bytes], shared: list[str]) -> Iterator[list[str]]:
    """Each row of a worksheet as the text its cells store, gaps filled with ""."""
    # Dates stay as Excel serial numbers; silver converts them (stg_spend_line,
    # stg_reference_pscg).
    for _, element in ElementTree.iterparse(stream):
        if element.tag != f"{_MAIN}row":
            continue
        row: list[str] = []
        for cell in element.iter(f"{_MAIN}c"):
            # Excel leaves empty cells out, so a cell's place comes from its reference.
            if ref := cell.get("r"):
                row += [""] * (_column(ref) - len(row))
            kind = cell.get("t")
            if kind == "inlineStr":
                row.append(_text(cell))
            elif kind == "s":
                row.append(shared[int(cell.findtext(f"{_MAIN}v", ""))])
            else:
                row.append(cell.findtext(f"{_MAIN}v", ""))
        element.clear()
        yield row


@contextmanager
def _xlsx_records(path: Path) -> Iterator[Records]:
    with zipfile.ZipFile(path) as zf:
        first, *others = _sheet_parts(zf).values()
        for part in others:
            with zf.open(part) as f:
                if any(e.tag == f"{_MAIN}c" for _, e in ElementTree.iterparse(f)):
                    raise ValueError(
                        f"{path}: cells in {part}, expected only one sheet"
                    )
        with zf.open(first) as f:
            rows = _sheet_rows(f, _shared_strings(zf))
            header = next(rows, [])
            # Trailing empty cells are left out too, so short rows are padded.
            padded = (row + [""] * (len(header) - len(row)) for row in rows)
            # A sheet row has no source line, so a reject keeps its cells joined by pipes.
            yield (
                (fields, "|".join(fields))
                for fields in itertools.chain([header], padded)
            )


def load_inyear(path: Path, bronze_dir: Path, source_url: str) -> list[LoadResult]:
    """Load every return in an in-year zip, or the one return in an XLSX, into bronze.

    Idempotent per return: one already in bronze at this parser version is skipped.
    Every file name is checked before anything loads. When the download at
    source_url is re-published with different bytes, its earlier returns are removed
    once the new ones are in place.
    """
    with path.open("rb") as f:
        container = hashlib.file_digest(f, "sha256")
    common = {
        "era": SOURCE_ERA,
        "parser_version": PARSER_VERSION,
        "source_url": source_url,
        "container_sha256": container.hexdigest(),
    }
    if path.suffix == ".xlsx":
        results = [
            load_records(
                _xlsx_records(path),
                container,
                bronze_dir,
                zip_member=None,
                source_bytes=path.stat().st_size,
                return_code=return_code(path.name),
                **common,
            )
        ]
    else:
        with zipfile.ZipFile(path) as zf:
            members = zf.infolist()
            codes = [return_code(m.filename) for m in members]
            if len(set(codes)) != len(codes) or not all(
                m.filename.endswith(".csv") for m in members
            ):
                raise ValueError(f"{path}: expected one CSV per return, got {codes}")
            results = []
            for member, code in zip(members, codes, strict=True):
                sha = hashlib.sha256()
                results.append(
                    load_records(
                        member_records(path, zf, member, sha, delimiter=","),
                        sha,
                        bronze_dir,
                        zip_member=member.filename,
                        source_bytes=member.file_size,
                        return_code=code,
                        **common,
                    )
                )
    remove_superseded(bronze_dir, SOURCE_ERA, source_url, {r.file_id for r in results})
    return results


def load_workbook(
    path: Path,
    bronze_dir: Path,
    source_url: str,
    *,
    era: str,
    parser_version: str,
    records: Callable[[Path], AbstractContextManager[Records]] = _xlsx_records,
) -> list[LoadResult]:
    """Load one file into bronze as <era>_raw, keyed by the sha256 of its bytes.

    records turns the file into a header and rows; by default the rows of an XLSX's
    one sheet.
    Idempotent: a file already in bronze at this parser version is skipped. When the file
    at source_url is re-published with different bytes, the earlier version is removed
    once the new one is in place.
    """
    with path.open("rb") as f:
        container = hashlib.file_digest(f, "sha256")
    result = load_records(
        records(path),
        container,
        bronze_dir,
        era=era,
        parser_version=parser_version,
        source_url=source_url,
        container_sha256=container.hexdigest(),
        zip_member=None,
        source_bytes=path.stat().st_size,
    )
    # Even after a skip: a crash may have stopped the last run before this, or the URL
    # may now serve bytes another URL already loaded.
    remove_superseded(bronze_dir, era, source_url, {result.file_id})
    return [result]


def load_annual(path: Path, bronze_dir: Path, source_url: str) -> list[LoadResult]:
    """Load one annual Outturn XLSX into bronze as oscar2_annual_raw."""
    return load_workbook(
        path, bronze_dir, source_url, era=ANNUAL_ERA, parser_version=PARSER_VERSION
    )


def main(argv: list[str] | None = None) -> None:
    """Command-line entry point: load one in-year zip or XLSX into bronze."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("path", type=Path, help="in-year zip or XLSX")
    parser.add_argument("--source-url", required=True, help="URL the file came from")
    parser.add_argument("--bronze-dir", type=Path, default=DEFAULT_BRONZE_DIR)
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    load_inyear(args.path, args.bronze_dir, args.source_url)


if __name__ == "__main__":
    main()
