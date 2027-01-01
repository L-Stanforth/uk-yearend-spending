import csv
import hashlib
import io
import zipfile
from dataclasses import replace
from decimal import Decimal
from pathlib import Path
from xml.sax.saxutils import escape

import duckdb
import pytest

from uk_yearend_spending.ingest.oscar1 import LoadResult
from uk_yearend_spending.ingest.oscar2 import load_annual, load_inyear, return_code

FIXTURE = (
    Path(__file__).parent
    / "fixtures/oscar2/Transparency_MFO_In_Year_data_2021-22_trimmed.zip"
)
URL = "https://example.test/Transparency_MFO_In_Year_data_2021-22.zip"
ANNUAL_FIXTURE = (
    Path(__file__).parent / "fixtures/oscar2/OSCAR_Annual_Data_2025-26_trimmed.xlsx"
)
NS = 'xmlns="http://schemas.openxmlformats.org/spreadsheetml/2006/main"'
RELS = 'xmlns="http://schemas.openxmlformats.org/package/2006/relationships"'
REL = "http://schemas.openxmlformats.org/officeDocument/2006/relationships"


def write_xlsx(
    path: Path,
    sheets: dict[str, list[list[str | float | Decimal]]],
    shared_strings: bool = True,
) -> Path:
    """A minimal XLSX with empty cells left out, as Excel writes it.

    Text goes in a shared strings table, as Excel does, or inline in each cell. An
    inline workbook gives its sheets' full paths, which are also valid. A Decimal is
    stored with exactly its digits.
    """
    shared: dict[str, int] = {}

    def cell(ref: str, value: str | float | Decimal) -> str:
        if not isinstance(value, str):
            return f'<c r="{ref}"><v>{value}</v></c>'
        if shared_strings:
            return (
                f'<c r="{ref}" t="s"><v>{shared.setdefault(value, len(shared))}</v></c>'
            )
        return f'<c r="{ref}" t="inlineStr"><is><t>{escape(value)}</t></is></c>'

    def sheet(rows: list[list[str | float | Decimal]]) -> str:
        body = "".join(
            f'<row r="{r}">'
            + "".join(
                cell(f"{chr(65 + c)}{r}", value)
                for c, value in enumerate(row)
                if value != ""
            )
            + "</row>"
            for r, row in enumerate(rows, start=1)
        )
        return f"<worksheet {NS}><sheetData>{body}</sheetData></worksheet>"

    ids = range(1, len(sheets) + 1)
    folder = "" if shared_strings else "/xl/"
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr(
            "_rels/.rels",
            f'<Relationships {RELS}><Relationship Id="rId1" '
            f'Type="{REL}/officeDocument" Target="xl/workbook.xml"/></Relationships>',
        )
        zf.writestr(
            "xl/workbook.xml",
            f'<workbook {NS} xmlns:r="{REL}"><sheets>'
            + "".join(
                f'<sheet name="{name}" sheetId="{i}" r:id="rId{i}"/>'
                for i, name in zip(ids, sheets, strict=True)
            )
            + "</sheets></workbook>",
        )
        zf.writestr(
            "xl/_rels/workbook.xml.rels",
            f"<Relationships {RELS}>"
            + "".join(
                f'<Relationship Id="rId{i}" Type="{REL}/worksheet" '
                f'Target="{folder}worksheets/sheet{i}.xml"/>'
                for i in ids
            )
            + "</Relationships>",
        )
        for i, rows in zip(ids, sheets.values(), strict=True):
            zf.writestr(f"xl/worksheets/sheet{i}.xml", sheet(rows))
        if shared:
            zf.writestr(
                "xl/sharedStrings.xml",
                f"<sst {NS}>"
                + "".join(f"<si><t>{escape(text)}</t></si>" for text in shared)
                + "</sst>",
            )
    return path


def make_zip(path: Path, members: dict[str, bytes]) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        for name, data in members.items():
            zf.writestr(name, data)
    return path


def table(bronze: Path, name: str, file_id: str) -> list[tuple]:
    path = bronze / name / f"{file_id}.parquet"
    return duckdb.execute(
        "SELECT * FROM read_parquet(?) ORDER BY row_number", [str(path)]
    ).fetchall()


def manifest(bronze: Path, file_id: str) -> dict:
    path = bronze / "source_file" / f"{file_id}.parquet"
    cursor = duckdb.execute("SELECT * FROM read_parquet(?)", [str(path)])
    names = [column[0] for column in cursor.description]
    (row,) = cursor.fetchall()
    return dict(zip(names, row, strict=True))


def files(bronze: Path) -> dict[str, bytes]:
    return {
        str(p.relative_to(bronze)): p.read_bytes()
        for p in bronze.rglob("*")
        if p.is_file()
    }


@pytest.mark.parametrize(
    ("name", "code"),
    [
        ("MFO-R00-2022-23.csv", "R00"),
        ("MFO-R09-202223.csv", "R09"),
        ("MFO-R12-2021-22.csv", "R12"),
        ("MFO_R13_25-26.xlsx", "R13"),
    ],
)
def test_return_code_comes_from_the_file_name(name: str, code: str) -> None:
    assert return_code(name) == code


@pytest.mark.parametrize(
    "name",
    ["MFO_R14_25-26.xlsx", "MFO-12-2021-22.csv", "MFO_R1_25-26.xlsx", "R12.csv"],
)
def test_file_name_without_a_return_code_is_refused(name: str) -> None:
    with pytest.raises(ValueError):
        return_code(name)


def test_fixture_loads_every_return_as_unchanged_text(tmp_path: Path) -> None:
    with zipfile.ZipFile(FIXTURE) as zf:
        members = {info.filename: zf.read(info) for info in zf.infolist()}

    results = load_inyear(FIXTURE, tmp_path, URL)

    assert [r.file_id for r in results] == [
        hashlib.sha256(data).hexdigest() for data in members.values()
    ]
    statuses = set()
    for result, (name, data) in zip(results, members.items(), strict=True):
        header, *rows = csv.reader(io.StringIO(data.decode("cp1252"), newline=""))
        code = name[4:7]
        file_id = result.file_id
        assert result == LoadResult(file_id, len(rows), len(rows), 0, skipped=False)
        assert table(tmp_path, "oscar2_inyear_raw", file_id) == [
            (file_id, code, n, *fields) for n, fields in enumerate(rows, start=1)
        ]
        raw = tmp_path / "oscar2_inyear_raw" / f"{file_id}.parquet"
        assert [
            c[0]
            for c in duckdb.execute(
                "DESCRIBE SELECT * FROM read_parquet(?)", [str(raw)]
            ).fetchall()
        ] == ["file_id", "return_code", "row_number", *header]
        expected = {
            "source_url": URL,
            "source_era": "oscar2_inyear",
            "zip_member": name,
            "return_label": code,
            "bytes": len(data),
            "rows_read": len(rows),
            "parse_status": "loaded",
        }
        record = manifest(tmp_path, file_id)
        assert {key: record[key] for key in expected} == expected
        statuses |= {row[header.index("STATUS_CODE")] for row in rows}
    assert {"R11", "R12", "R13"} <= {r[4:7] for r in members}
    assert {"Confirmed", "Locked"} <= statuses


def test_annual_workbook_loads_as_its_own_era_with_one_manifest(tmp_path: Path) -> None:
    (result,) = load_annual(ANNUAL_FIXTURE, tmp_path, URL)

    file_id = hashlib.sha256(ANNUAL_FIXTURE.read_bytes()).hexdigest()
    assert result == LoadResult(file_id, 37, 37, 0, skipped=False)
    raw = tmp_path / "oscar2_annual_raw" / f"{file_id}.parquet"
    cursor = duckdb.execute(
        "SELECT * FROM read_parquet(?) ORDER BY row_number", [str(raw)]
    )
    names = [c[0] for c in cursor.description]
    rows = [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]
    assert names[:3] == ["file_id", "row_number", "YEAR_NO"] and len(names) == 93
    assert [r["row_number"] for r in rows] == list(range(1, 38))
    assert {(r["VERSION_CODE"], r["MONTH_SHORT_NAME"]) for r in rows} == {
        ("Outturn", "P00")
    }
    del_totals: dict[tuple[str, str], Decimal] = {}
    for r in rows:
        if r["CONTROL_BUDGET_L1_LONG_NAME"] == "DEL":
            key = (r["DEPARTMENT_GROUP_CODE"], r["ECONOMIC_BUDGET_CODE"])
            del_totals[key] = del_totals.get(key, Decimal(0)) + Decimal(r["AMOUNT"])
    # £ thousands as stored: MHCLG local government's RDEL and the Home Office's n/a income
    assert del_totals == {
        ("CLG085.GROUP", "RESOURCE"): Decimal(13812522),
        ("HOF034.GROUP", "n/a"): Decimal(-5283350),
    }
    record = manifest(tmp_path, file_id)
    assert (record["source_era"], record["zip_member"], record["rows_read"]) == (
        "oscar2_annual",
        None,
        37,
    )


@pytest.mark.parametrize("shared_strings", [True, False])
def test_xlsx_return_loads_its_first_sheet_as_stored_text(
    tmp_path: Path, shared_strings: bool
) -> None:
    path = write_xlsx(
        tmp_path / "MFO_R13_25-26.xlsx",
        {
            "Transparency_report_MFO_REPORTI": [
                ["YEAR_NO", "STATUS_CODE", "ROW_DESCRIPTION", "AMOUNT", "DATA_ID"],
                [202526, "Confirmed", "", 6954, ""],
                [202526, "Locked", "R&D <net>", Decimal("13260.834999999999"), "x, y"],
            ],
            "Sheet1": [],
        },
        shared_strings,
    )
    bronze = tmp_path / "bronze"

    (result,) = load_inyear(path, bronze, URL)

    file_id = hashlib.sha256(path.read_bytes()).hexdigest()
    assert result == LoadResult(file_id, 2, 2, 0, skipped=False)
    assert table(bronze, "oscar2_inyear_raw", file_id) == [
        (file_id, "R13", 1, "202526", "Confirmed", "", "6954", ""),
        (
            file_id,
            "R13",
            2,
            "202526",
            "Locked",
            "R&D <net>",
            "13260.834999999999",
            "x, y",
        ),
    ]
    record = manifest(bronze, file_id)
    assert (record["zip_member"], record["return_label"]) == (None, "R13")
    assert record["container_sha256"] == file_id


def test_xlsx_with_rows_on_a_second_sheet_is_refused(tmp_path: Path) -> None:
    path = write_xlsx(
        tmp_path / "MFO_R13_25-26.xlsx",
        {"Data": [["A"], [1]], "More": [["A"], [2]]},
    )
    bronze = tmp_path / "bronze"

    with pytest.raises(ValueError):
        load_inyear(path, bronze, URL)

    assert files(bronze) == {}


def test_zip_with_an_unexpected_file_name_loads_nothing(tmp_path: Path) -> None:
    good = b"A,B\r\n1,2\r\n"
    path = make_zip(
        tmp_path / "in.zip", {"MFO-R01-2021-22.csv": good, "notes.csv": good}
    )
    bronze = tmp_path / "bronze"

    with pytest.raises(ValueError):
        load_inyear(path, bronze, URL)

    assert files(bronze) == {}


def test_malformed_rows_go_to_rejects_and_rows_are_conserved(tmp_path: Path) -> None:
    text = (
        'A,B,C\r\n1,"a, b",-41\r\n2,short\r\n3,"two\r\nlines",\r\n4,long,x,y\r\n'
    ).encode("cp1252")
    bronze = tmp_path / "bronze"

    (result,) = load_inyear(
        make_zip(tmp_path / "in.zip", {"MFO-R12-2021-22.csv": text}), bronze, URL
    )

    file_id = result.file_id
    assert table(bronze, "oscar2_inyear_raw", file_id) == [
        (file_id, "R12", 1, "1", "a, b", "-41"),
        (file_id, "R12", 3, "3", "two\r\nlines", ""),
    ]
    assert table(bronze, "rejects", file_id) == [
        (file_id, 2, "2,short", "expected 3 fields, got 2"),
        (file_id, 4, "4,long,x,y", "expected 3 fields, got 4"),
    ]
    assert result == LoadResult(file_id, 4, 2, 2, skipped=False)


def test_loading_the_same_file_twice_leaves_bronze_unchanged(tmp_path: Path) -> None:
    first = load_inyear(FIXTURE, tmp_path, URL)
    before = files(tmp_path)

    second = load_inyear(FIXTURE, tmp_path, URL)

    assert len(before) == 3 * len(first)
    assert files(tmp_path) == before
    assert second == [replace(result, skipped=True) for result in first]


def test_republished_zip_replaces_every_earlier_return(tmp_path: Path) -> None:
    bronze = tmp_path / "bronze"
    header = b"A,B\r\n"
    load_inyear(
        make_zip(
            tmp_path / "old.zip",
            {
                "MFO-R08-2022-23.csv": header + b"8,old\r\n",
                "MFO-R09-202223.csv": header + b"9,old\r\n",
            },
        ),
        bronze,
        URL,
    )

    new = load_inyear(
        make_zip(
            tmp_path / "new.zip",
            {
                "MFO-R08-2022-23.csv": header + b"8,new\r\n",
                "MFO-R09-2022-23.csv": header + b"9,new\r\n",
            },
        ),
        bronze,
        URL,
    )

    for name in ("oscar2_inyear_raw", "rejects", "source_file"):
        assert sorted(p.stem for p in (bronze / name).glob("*.parquet")) == sorted(
            r.file_id for r in new
        )
