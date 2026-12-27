from dataclasses import replace
from pathlib import Path

import duckdb
import pytest

from uk_yearend_spending.ingest.reference import (
    HEADER,
    load_reference_pesa,
    table_records,
)

FIXTURE = Path(__file__).parent / "fixtures/reference/PSS_Nov_2026_Budgets_trimmed.xlsx"
URL = "https://example.test/PSS_Nov_2026_Budgets.xlsx"
YEARS = ["", "2024-25", "2025-26", "2026-27"]
STATUSES = ["", "outturn", "outturn", "plans"]


def bronze_rows(bronze: Path, file_id: str) -> list[dict[str, str]]:
    path = bronze / "reference_pesa_raw" / f"{file_id}.parquet"
    cursor = duckdb.execute(
        "SELECT * FROM read_parquet(?) ORDER BY row_number", [str(path)]
    )
    names = [column[0] for column in cursor.description]
    return [dict(zip(names, row, strict=True)) for row in cursor.fetchall()]


def test_fixture_loads_every_figure_as_published_text(tmp_path: Path) -> None:
    (result,) = load_reference_pesa(FIXTURE, tmp_path, URL)
    rows = bronze_rows(tmp_path, result.file_id)

    assert (result.rows_read, result.rows_loaded, result.rows_rejected) == (
        1740,
        1740,
        0,
    )
    assert len(rows) == 1740
    by_key = {(r["table_id"], r["section"], r["row_label"], r["fy"]): r for r in rows}
    # Labels keep their footnote markers and the trailing space they're published with
    lg = by_key[
        (
            "Table_2",
            "Resource DEL by departmental group",
            "MHCLG - Local Government ",
            "2025-26",
        )
    ]
    assert (lg["unit"], lg["fy_status"], lg["value"]) == (
        "£ million",
        "outturn",
        "13813",
    )
    assert lg["table_title"] == "Table 2 Resource DEL, 2021-22 to 2025-26"
    assert {r["unit"] for r in rows if r["table_id"] == "Table_8_(a)"} == {"£ billion"}
    assert {r["fy"] for r in rows} == {
        "2021-22",
        "2022-23",
        "2023-24",
        "2024-25",
        "2025-26",
    }
    assert (
        "Table_2",
        "Resource DEL by departmental group",
        "Scottish Government (1)",
    ) in {key[:3] for key in by_key}


def test_sections_keep_repeated_labels_apart_and_dashes_stay() -> None:
    rows = [
        ["Table 1.3 Resource budgets"],
        ["", "", "", "£ million"],
        YEARS,
        STATUSES,
        ["Resource DEL by departmental group"],
        ["Health and Social Care", "180", "190", "200"],
        ["Resource AME by departmental group"],
        ["Health and Social Care", "-", "4.5", ""],
        ["(1) A footnote."],
    ]

    records = list(table_records("Table_1_3", rows))

    assert all(len(record) == len(HEADER) for record in records)
    assert [(r[3], r[5], r[6], r[7]) for r in records] == [
        ("Resource DEL by departmental group", "2024-25", "outturn", "180"),
        ("Resource DEL by departmental group", "2025-26", "outturn", "190"),
        ("Resource DEL by departmental group", "2026-27", "plans", "200"),
        ("Resource AME by departmental group", "2024-25", "outturn", "-"),
        ("Resource AME by departmental group", "2025-26", "outturn", "4.5"),
    ]
    assert {(r[1], r[2], r[4]) for r in records} == {
        ("Table 1.3 Resource budgets", "£ million", "Health and Social Care")
    }


@pytest.mark.parametrize(
    "rows",
    [
        [["Table 9"], ["Department", "Outturn"], ["Education", "5"]],
        [
            ["Table 9"],
            YEARS,
            ["", "outturn", "", "plans"],
            ["Education", "1", "2", "3"],
        ],
        [["Table 9"], YEARS, STATUSES, ["Education", "1", "2", "3", "4"]],
        [["Table 9"], YEARS, STATUSES, ["", "1", "2", "3"]],
    ],
    ids=["no_year_row", "year_without_status", "figure_off_the_table", "no_label"],
)
def test_a_layout_the_parser_cant_place_stops_the_load(rows: list[list[str]]) -> None:
    with pytest.raises(ValueError):
        list(table_records("Table_9", rows))


def test_loading_the_same_workbook_twice_leaves_bronze_unchanged(
    tmp_path: Path,
) -> None:
    first = load_reference_pesa(FIXTURE, tmp_path, URL)
    before = {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()}

    second = load_reference_pesa(FIXTURE, tmp_path, URL)

    assert len(before) == 3
    assert {p: p.read_bytes() for p in tmp_path.rglob("*") if p.is_file()} == before
    assert second == [replace(result, skipped=True) for result in first]
