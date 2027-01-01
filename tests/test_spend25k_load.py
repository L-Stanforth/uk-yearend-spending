import zipfile
from pathlib import Path

import duckdb
import pytest
from test_oscar2 import write_xlsx

from uk_yearend_spending.ingest import oscar2, spend25k_load
from uk_yearend_spending.ingest.spend25k_load import column_name, decode, load_spend25k

URL = "https://example.test/media/abc/spend.csv"
ODS_NS = (
    'xmlns:office="urn:oasis:names:tc:opendocument:xmlns:office:1.0" '
    'xmlns:table="urn:oasis:names:tc:opendocument:xmlns:table:1.0" '
    'xmlns:text="urn:oasis:names:tc:opendocument:xmlns:text:1.0"'
)


def rows(bronze: Path, table: str = "spend_line_raw") -> list[dict]:
    cursor = duckdb.execute(
        "SELECT * EXCLUDE (file_id) FROM read_parquet(?) ORDER BY row_number",
        [str(bronze / table / "*.parquet")],
    )
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


@pytest.mark.parametrize(
    ("cell", "name"),
    [
        (" Expense_Type ", "expense type"),
        ("EXPENSE  AREA (Rev)", "expense area (rev)"),
        ("'department_family", "department family"),
        ("\ufeffDepartment Family", "department family"),
        (" £ ", "£"),
        ("", ""),
    ],
)
def test_column_name_tidies_case_spacing_and_underscores(cell: str, name: str) -> None:
    assert column_name(cell) == name


def test_a_byte_windows_1252_leaves_undefined_decodes_as_latin_1() -> None:
    assert decode(b"CAF\xc9 \x81LTD") == "CAFÉ \x81LTD"


def test_cp1252_csv_loads_as_published_below_its_title_lines(tmp_path: Path) -> None:
    csv_bytes = (
        "Cabinet Office spend over £25,000,,,\r\n"
        # A title line can hold a header name; the header row holds three and an amount
        "Entity,Cabinet Office,,\r\n"
        ",,,\r\n"
        "Department Family,Entity,Date,Expense Type,Supplier, £ ,,\r\n"
        'CO,Core,01/03/2020,IT,EXAMPLE LTD,"£30,000.00",,\r\n'
        ",,,,,,,\r\n"
        "CO,Core,02/03/2020,IT,OTHER LTD,-26000\r\n"
        "CO,Core,03/03/2020,IT,THIRD LTD,27000,,,stray note\r\n"
    ).encode("cp1252")
    path = tmp_path / "spend.csv"
    path.write_bytes(csv_bytes)

    (result,) = load_spend25k(path, tmp_path / "bronze", URL)

    bronze = tmp_path / "bronze"
    assert [(r["row_number"], r["supplier"], r["£"]) for r in rows(bronze)] == [
        (1, "EXAMPLE LTD", "£30,000.00"),
        # A short row is padded; a blank row isn't a record
        (2, "OTHER LTD", "-26000"),
    ]
    assert list(rows(bronze)[0]) == [
        "row_number",
        "sheet",
        "department family",
        "entity",
        "date",
        "expense type",
        "supplier",
        "£",
    ]
    # A value beyond the header goes to the £25k rejects, never the published table
    (reject,) = rows(bronze, "spend_reject")
    assert reject["row_number"] == 3
    assert "stray note" in reject["raw_text"]
    assert not (bronze / "rejects").exists()
    assert (result.rows_read, result.rows_loaded, result.rows_rejected) == (3, 2, 1)


def test_utf8_csv_with_lone_cr_line_ends_reads_every_line(tmp_path: Path) -> None:
    path = tmp_path / "spend.csv"
    path.write_bytes(
        "\ufeffSupplier,Date,Amount,Description\r"
        'EXAMPLE LTD,01/04/2019,50000,"Two\rlines"\r'
        "CAFÉ LTD,02/04/2019,60000,Coffee\r".encode()
    )

    load_spend25k(path, tmp_path / "bronze", URL)

    assert [(r["supplier"], r["description"]) for r in rows(tmp_path / "bronze")] == [
        ("EXAMPLE LTD", "Two\rlines"),
        ("CAFÉ LTD", "Coffee"),
    ]


def test_xlsx_named_csv_loads_every_sheet_with_its_name(tmp_path: Path) -> None:
    header = ["Entity", "Payment Date", "Supplier", "Amount"]
    path = write_xlsx(
        tmp_path / "spend.xlsx",
        {
            "Apr-16": [
                ["CICA spend"],
                [],
                header,
                ["CICA", 42461, "EXAMPLE LTD", 30000],
            ],
            "Notes": [],
            "May-16": [header, ["CICA", 42491, "OTHER LTD", 40000.5]],
        },
    )
    path = path.rename(tmp_path / "spend.csv")

    load_spend25k(path, tmp_path / "bronze", URL)

    assert [
        (r["sheet"], r["payment date"], r["supplier"], r["amount"])
        for r in rows(tmp_path / "bronze")
    ] == [
        ("Apr-16", "42461", "EXAMPLE LTD", "30000"),
        ("May-16", "42491", "OTHER LTD", "40000.5"),
    ]


def write_ods(path: Path, table_rows: str) -> Path:
    content = (
        f"<office:document-content {ODS_NS}><office:body><office:spreadsheet>"
        f'<table:table table:name="Sheet1">{table_rows}</table:table>'
        "</office:spreadsheet></office:body></office:document-content>"
    )
    with zipfile.ZipFile(path, "w") as zf:
        zf.writestr("mimetype", "application/vnd.oasis.opendocument.spreadsheet")
        zf.writestr("content.xml", content)
    return path


def test_ods_keeps_stored_values_and_reads_repeats(tmp_path: Path) -> None:
    def text(value: str) -> str:
        return f"<table:table-cell><text:p>{value}</text:p></table:table-cell>"

    path = write_ods(
        tmp_path / "spend.ods",
        "<table:table-row>"
        + text("Date")
        + text("Supplier")
        + text("Amount")
        + '<table:table-cell table:number-columns-repeated="16000"/>'
        "</table:table-row>"
        '<table:table-row table:number-rows-repeated="2">'
        '<table:table-cell office:value-type="date" office:date-value="2016-04-05">'
        "<text:p>05/04/16</text:p></table:table-cell>"
        '<table:table-cell><text:p>EXAMPLE<text:s text:c="2"/>LTD</text:p>'
        "</table:table-cell>"
        '<table:table-cell office:value-type="currency" office:value="30000.25">'
        "<text:p>£30,000.25</text:p></table:table-cell>"
        "</table:table-row>"
        '<table:table-row table:number-rows-repeated="1048570">'
        '<table:table-cell table:number-columns-repeated="16000"/></table:table-row>',
    )

    load_spend25k(path, tmp_path / "bronze", URL)

    assert [
        (r["date"], r["supplier"], r["amount"]) for r in rows(tmp_path / "bronze")
    ] == [
        ("2016-04-05", "EXAMPLE  LTD", "30000.25"),
        ("2016-04-05", "EXAMPLE  LTD", "30000.25"),
    ]


def test_file_without_a_header_row_loads_only_with_a_listed_header(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    path = tmp_path / "spend.csv"
    path.write_bytes(b'1,CAB,Cabinet Office,22-Jan-24,4 NET,"65,668.00"\n')
    with pytest.raises(ValueError, match="no header row"):
        load_spend25k(path, tmp_path / "bronze", URL)

    listed = tmp_path / "missing_headers.csv"
    listed.write_text(
        "url,header,reason\n"
        f"{URL},|Departmental Family|Entity|Date|Supplier|Amount,published without one\n"
    )
    monkeypatch.setattr(spend25k_load, "MISSING_HEADERS", listed)
    load_spend25k(path, tmp_path / "bronze", URL)

    ((row),) = rows(tmp_path / "bronze")
    assert (row["column 1"], row["entity"], row["amount"]) == (
        "1",
        "Cabinet Office",
        "65,668.00",
    )


def test_sheets_with_different_headers_load_with_every_column(tmp_path: Path) -> None:
    path = write_xlsx(
        tmp_path / "spend.xlsx",
        {
            "Sep-16": [
                ["Date", "Supplier", "Amount", "Postcode"],
                ["1", "X", "3", "AB1"],
            ],
            "Oct-16": [["Date", "Supplier", "Amount"], ["2", "Y", "4"]],
        },
    )

    load_spend25k(path, tmp_path / "bronze", URL)

    assert [
        (r["sheet"], r["supplier"], r["postcode"]) for r in rows(tmp_path / "bronze")
    ] == [("Sep-16", "X", "AB1"), ("Oct-16", "Y", "")]


def test_loading_the_same_file_twice_is_skipped(tmp_path: Path) -> None:
    path = tmp_path / "spend.csv"
    path.write_bytes(b"Date,Supplier,Amount\n01/04/2020,EXAMPLE LTD,30000\n")
    (first,) = load_spend25k(path, tmp_path / "bronze", URL)
    (second,) = load_spend25k(path, tmp_path / "bronze", URL)
    assert not first.skipped
    assert second.skipped
    assert second.file_id == first.file_id


def test_unnamed_columns_no_row_uses_are_left_out_wherever_they_sit(
    tmp_path: Path,
) -> None:
    gap = "," * 300
    path = tmp_path / "spend.csv"
    path.write_bytes(
        f"Date,,,Supplier,Amount{gap},jul-19\r\n"
        f"01/07/2019,,ref 7,EXAMPLE LTD,30000{gap},\r\n"
        f"02/07/2019,,,OTHER LTD,40000{gap},\r\n".encode()
    )

    load_spend25k(path, tmp_path / "bronze", URL)

    first, _ = rows(tmp_path / "bronze")
    # The stray label far to the right is a named column, so it stays
    assert list(first)[1:] == [
        "sheet",
        "date",
        "column 3",
        "supplier",
        "amount",
        "jul-19",
    ]
    assert first["column 3"] == "ref 7"


def test_spreadsheet_values_beyond_the_header_load_as_an_unnamed_column(
    tmp_path: Path,
) -> None:
    path = write_xlsx(
        tmp_path / "spend.xlsx",
        {
            "Mar-25": [
                ["Date", "Supplier", "Total"],
                ["1", "X", "3", "", "7"],
                ["2", "Y", "4"],
            ]
        },
    )

    (result,) = load_spend25k(path, tmp_path / "bronze", URL)

    assert result.rows_rejected == 0
    first, second = rows(tmp_path / "bronze")
    assert list(first)[-2:] == ["total", "column 5"]
    assert (first["column 5"], second["column 5"]) == ("7", "")


def test_csv_row_split_by_a_bare_line_break_is_rejected(tmp_path: Path) -> None:
    path = tmp_path / "spend.csv"
    # Column 2 is unnamed and unused, so three columns are kept, as many as the first half has
    path.write_bytes(b"Date,,Supplier,Amount\r\n01/03/2020,,ACME\rLTD,30000\r\n")

    result = load_spend25k(path, tmp_path / "bronze", URL)[0]

    assert (result.rows_loaded, result.rows_rejected) == (0, 2)


def test_rerun_after_a_crash_removes_the_superseded_version(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    bronze, path = tmp_path / "bronze", tmp_path / "spend.csv"
    path.write_bytes(b"Date,Supplier,Amount\r\n01/03/2020,ACME LTD,30000\r\n")
    load_spend25k(path, bronze, URL)
    path.write_bytes(b"Date,Supplier,Amount\r\n01/03/2020,ACME LTD,31000\r\n")

    def crash(*args: object) -> None:
        raise RuntimeError("crash before the old version is removed")

    with monkeypatch.context() as patch:
        patch.setattr(oscar2, "remove_superseded", crash)
        with pytest.raises(RuntimeError):
            load_spend25k(path, bronze, URL)
    load_spend25k(path, bronze, URL)

    assert [r["amount"] for r in rows(bronze)] == ["31000"]
