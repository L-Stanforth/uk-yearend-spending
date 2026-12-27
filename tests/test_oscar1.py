import csv
import hashlib
import io
import zipfile
from dataclasses import replace
from pathlib import Path

import duckdb
import pytest

from uk_yearend_spending.ingest.oscar1 import (
    BATCH_ROWS,
    DEFLATE64,
    LoadResult,
    load_oscar1_zip,
)

FIXTURE = (
    Path(__file__).parent / "fixtures/oscar1/2021_OSCAR_Extract_2019_20_trimmed.zip"
)
URL = "https://example.test/2021_OSCAR_Extract_2019_20.zip"


def make_zip(path: Path, text: bytes) -> Path:
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED) as zf:
        zf.writestr("extract.txt", text)
    return path


def make_deflate64_zip(path: Path, text: bytes) -> Path:
    """A one-member zip labelled Deflate64, as Windows writes the November 2022 extracts.

    Stored deflate blocks (level 0) decode the same under Deflate64, so relabelling the
    compression method in both headers gives a valid Deflate64 member.
    """
    with zipfile.ZipFile(path, "w", zipfile.ZIP_DEFLATED, compresslevel=0) as zf:
        zf.writestr("extract.txt", text)
    data = bytearray(path.read_bytes())
    for signature, offset in ((b"PK\x03\x04", 8), (b"PK\x01\x02", 10)):
        at = data.index(signature) + offset
        data[at : at + 2] = (DEFLATE64).to_bytes(2, "little")
    path.write_bytes(data)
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


def test_fixture_loads_every_row_as_unchanged_text(tmp_path: Path) -> None:
    with zipfile.ZipFile(FIXTURE) as zf:
        (member,) = zf.infolist()
        data = zf.read(member)
    header, *source = csv.reader(
        io.StringIO(data.decode("cp1252"), newline=""), delimiter="|"
    )
    file_id = hashlib.sha256(data).hexdigest()

    result = load_oscar1_zip(FIXTURE, tmp_path, URL)

    n = len(source)
    assert result == LoadResult(file_id, n, n, 0, skipped=False)
    raw = tmp_path / "oscar1_raw" / f"{file_id}.parquet"
    schema = duckdb.execute(
        "DESCRIBE SELECT * FROM read_parquet(?)", [str(raw)]
    ).fetchall()
    assert [column[:2] for column in schema] == [
        ("file_id", "VARCHAR"),
        ("row_number", "BIGINT"),
        *((name, "VARCHAR") for name in header),
    ]
    assert table(tmp_path, "oscar1_raw", file_id) == [
        (file_id, n, *fields) for n, fields in enumerate(source, start=1)
    ]
    assert any("\n" in value for fields in source for value in fields)
    assert table(tmp_path, "rejects", file_id) == []

    expected = {
        "container_sha256": hashlib.sha256(FIXTURE.read_bytes()).hexdigest(),
        "source_url": URL,
        "source_era": "oscar1",
        "zip_member": member.filename,
        "bytes": len(data),
        "rows_read": n,
        "rows_loaded": n,
        "rows_rejected": 0,
        "parse_status": "loaded",
    }
    record = manifest(tmp_path, file_id)
    assert {key: record[key] for key in expected} == expected


def test_malformed_rows_go_to_rejects_and_rows_are_conserved(tmp_path: Path) -> None:
    text = (
        '"A"|"B"|"C"\r\n'
        '"1"|""|"-000000014420995."\r\n'
        '"2"|"short"\r\n'
        '"3"|"long"|"x"|"y"\r\n'
        '"4"|"two\r\nlines"|" "\r\n'
    ).encode("cp1252")
    bronze = tmp_path / "bronze"

    result = load_oscar1_zip(make_zip(tmp_path / "in.zip", text), bronze, URL)

    file_id = result.file_id
    assert table(bronze, "oscar1_raw", file_id) == [
        (file_id, 1, "1", "", "-000000014420995."),
        (file_id, 4, "4", "two\r\nlines", " "),
    ]
    assert table(bronze, "rejects", file_id) == [
        (file_id, 2, '"2"|"short"', "expected 3 fields, got 2"),
        (file_id, 3, '"3"|"long"|"x"|"y"', "expected 3 fields, got 4"),
    ]
    assert result == LoadResult(file_id, 4, 2, 2, skipped=False)
    expected = {
        "rows_read": 4,
        "rows_loaded": 2,
        "rows_rejected": 2,
        "parse_status": "loaded_with_rejects",
    }
    record = manifest(bronze, file_id)
    assert {key: record[key] for key in expected} == expected


def test_loading_the_same_file_twice_leaves_bronze_unchanged(tmp_path: Path) -> None:
    first = load_oscar1_zip(FIXTURE, tmp_path, URL)
    before = files(tmp_path)

    second = load_oscar1_zip(FIXTURE, tmp_path, URL)

    assert sorted(before) == [
        f"{name}/{first.file_id}.parquet"
        for name in ("oscar1_raw", "rejects", "source_file")
    ]
    assert files(tmp_path) == before
    assert second == replace(first, skipped=True)


def test_republished_file_replaces_the_earlier_version(tmp_path: Path) -> None:
    bronze = tmp_path / "bronze"
    header = b'"A"|"B"\r\n'
    old = load_oscar1_zip(
        make_zip(tmp_path / "old.zip", header + b'"1"|"old"\r\n'), bronze, URL
    )
    other = load_oscar1_zip(
        make_zip(tmp_path / "other.zip", header + b'"1"|"other"\r\n'),
        bronze,
        "https://example.test/other.zip",
    )

    new = load_oscar1_zip(
        make_zip(tmp_path / "new.zip", header + b'"1"|"new"\r\n'), bronze, URL
    )

    assert old.file_id != new.file_id
    for name in ("oscar1_raw", "rejects", "source_file"):
        assert sorted(p.stem for p in (bronze / name).glob("*.parquet")) == sorted(
            [new.file_id, other.file_id]
        )
    assert table(bronze, "oscar1_raw", new.file_id) == [(new.file_id, 1, "1", "new")]


def test_failure_part_way_through_leaves_bronze_untouched(tmp_path: Path) -> None:
    bronze = tmp_path / "bronze"
    header = b'"A"|"B"\r\n'
    load_oscar1_zip(
        make_zip(tmp_path / "old.zip", header + b'"1"|"old"\r\n'), bronze, URL
    )
    before = files(bronze)
    # 0x81 has no character in cp1252, so decoding fails after the first batch is written.
    text = header + b'"1"|"x"\r\n' * (BATCH_ROWS + 10) + b'"2"|"\x81"\r\n'

    with pytest.raises(UnicodeDecodeError):
        load_oscar1_zip(make_zip(tmp_path / "bad.zip", text), bronze, URL)

    assert files(bronze) == before


def test_deflate64_member_loads_the_same_rows_as_deflate(tmp_path: Path) -> None:
    text = b'"A"|"B"\r\n"1"|"x"\r\n"2"|"two\r\nlines"\r\n'
    deflate64 = make_deflate64_zip(tmp_path / "d64.zip", text)
    with zipfile.ZipFile(deflate64) as zf:
        assert zf.infolist()[0].compress_type == DEFLATE64

    result = load_oscar1_zip(deflate64, tmp_path / "bronze", URL)

    file_id = hashlib.sha256(text).hexdigest()
    assert result == LoadResult(file_id, 2, 2, 0, skipped=False)
    assert table(tmp_path / "bronze", "oscar1_raw", file_id) == [
        (file_id, 1, "1", "x"),
        (file_id, 2, "2", "two\r\nlines"),
    ]


def test_corrupt_deflate64_member_leaves_bronze_untouched(tmp_path: Path) -> None:
    bronze = tmp_path / "bronze"
    load_oscar1_zip(
        make_zip(tmp_path / "old.zip", b'"A"|"B"\r\n"1"|"old"\r\n'), bronze, URL
    )
    before = files(bronze)
    path = make_deflate64_zip(
        tmp_path / "bad.zip", b'"A"|"B"\r\n' + b'"1"|"x"\r\n' * 100
    )
    data = bytearray(path.read_bytes())
    data[len(data) // 2] ^= 0xFF
    path.write_bytes(data)

    with pytest.raises(RuntimeError):
        load_oscar1_zip(path, bronze, URL)

    assert files(bronze) == before
