"""Load an HM Treasury OSCAR I extract zip into bronze Parquet.

Each zip holds one pipe-delimited, cp1252 text file of about 3 GB. It is streamed
straight to Parquet, never held in memory or extracted to disk whole. Every source
column stays as text. Members compressed with Deflate64, which Windows uses for files
over 2 GB and zipfile can't read, stream through Info-ZIP unzip instead. Outputs are
keyed by file_id, the sha256 of the member's bytes:

    oscar1_raw/<file_id>.parquet   every well-formed row, plus file_id and row_number
    rejects/<file_id>.parquet      rows whose field count doesn't match the header
    source_file/<file_id>.parquet  one manifest row with lineage and row counts
"""

import argparse
import csv
import hashlib
import logging
import os
import shutil
import subprocess
import tempfile
import zipfile
from collections.abc import Iterable, Iterator
from contextlib import contextmanager
from dataclasses import dataclass
from pathlib import Path
from typing import IO

import duckdb

PARSER_VERSION = "1"
SOURCE_ERA = "oscar1"
ENCODING = "cp1252"
BATCH_ROWS = 25_000
DEFAULT_BRONZE_DIR = Path("data/bronze")
DEFLATE64 = 9

log = logging.getLogger(__name__)

# The manifest is last: it is written last and removed last, so its presence
# means the other two outputs are complete.
_TABLES = ("oscar1_raw", "rejects", "source_file")

# Parsed rows are written in batches with _CSV_OUT and read back by DuckDB with
# _READ_CSV. Every field is quoted and quoted nulls are off, so an empty source
# field stays an empty string rather than becoming NULL.
_CSV_OUT = {"delimiter": "|", "quoting": csv.QUOTE_ALL, "lineterminator": "\n"}
_READ_CSV = """read_csv(?, delim = '|', quote = '"', escape = '"', header = false,
    auto_detect = false, strict_mode = true, allow_quoted_nulls = false, columns = ?)"""

# One thread and small row groups keep peak memory near 0.4 GB for a 3 GB member.
_DUCKDB_CONFIG = {"threads": 1, "memory_limit": "512MB"}
_PARQUET = "FORMAT parquet, COMPRESSION zstd, ROW_GROUP_SIZE 32768"
_REJECT_COLUMNS = {"row_number": "BIGINT", "raw_text": "VARCHAR", "reason": "VARCHAR"}


@dataclass(frozen=True)
class LoadResult:
    """Row counts for one loaded file. `skipped` is true when bronze already had it."""

    file_id: str
    rows_read: int
    rows_loaded: int
    rows_rejected: int
    skipped: bool


def iter_records(lines: Iterable[bytes]) -> Iterator[tuple[list[str], str]]:
    """Parse OSCAR I lines into (fields, raw_text) records, header first.

    A quoted field can hold a line break, so one record can span several lines;
    raw_text is the record's exact source text.
    """
    consumed: list[str] = []

    def decoded() -> Iterator[str]:
        for line in lines:
            text = line.decode(ENCODING)
            consumed.append(text)
            yield text

    for fields in csv.reader(decoded(), delimiter="|"):
        yield fields, "".join(consumed)
        consumed.clear()


def load_oscar1_zip(zip_path: Path, bronze_dir: Path, source_url: str) -> LoadResult:
    """Load the one member of an OSCAR I zip into bronze.

    Idempotent: if bronze already holds this zip's member at this parser version,
    nothing is written. When the file at source_url is re-published with different
    bytes, the earlier version's outputs are removed once the new one is in place.
    """
    with zip_path.open("rb") as f:
        container_sha256 = hashlib.file_digest(f, "sha256").hexdigest()
    with zipfile.ZipFile(zip_path) as zf:
        members = zf.infolist()
        if len(members) != 1:
            raise ValueError(f"{zip_path} has {len(members)} members, expected 1")
        member = members[0]
        result = _already_loaded(bronze_dir, container_sha256, member.filename)
        if result is None:
            result = _load_member(
                zip_path, zf, member, container_sha256, bronze_dir, source_url
            )
    _remove_superseded(bronze_dir, source_url, member.filename, result.file_id)
    return result


def _output(bronze_dir: Path, table: str, file_id: str) -> Path:
    return bronze_dir / table / f"{file_id}.parquet"


def _manifest_rows(bronze_dir: Path, where: str, params: list[str]) -> list[tuple]:
    folder = bronze_dir / "source_file"
    if not any(folder.glob("*.parquet")):
        return []
    with duckdb.connect() as con:
        return con.execute(
            f"""SELECT file_id, rows_read, rows_loaded, rows_rejected
            FROM read_parquet(?) WHERE {where}""",
            [str(folder / "*.parquet"), *params],
        ).fetchall()


def _already_loaded(
    bronze_dir: Path, container_sha256: str, zip_member: str
) -> LoadResult | None:
    rows = _manifest_rows(
        bronze_dir,
        "container_sha256 = ? AND zip_member = ? AND parser_version = ?",
        [container_sha256, zip_member, PARSER_VERSION],
    )
    if not rows or not all(
        _output(bronze_dir, t, rows[0][0]).exists() for t in _TABLES
    ):
        return None
    log.info("Already in bronze, skipping: %s", rows[0][0])
    return LoadResult(*rows[0], skipped=True)


def _remove_superseded(
    bronze_dir: Path, source_url: str, zip_member: str, file_id: str
) -> None:
    for old_id, *_ in _manifest_rows(
        bronze_dir,
        "source_url = ? AND zip_member = ? AND file_id <> ?",
        [source_url, zip_member, file_id],
    ):
        log.info("Removing superseded file %s", old_id)
        for table in _TABLES:
            _output(bronze_dir, table, old_id).unlink(missing_ok=True)


@contextmanager
def open_member(
    zip_path: Path, zf: zipfile.ZipFile, member: zipfile.ZipInfo
) -> Iterator[IO[bytes]]:
    """Stream a zip member's bytes, through Info-ZIP unzip when it's Deflate64."""
    if member.compress_type != DEFLATE64:
        with zf.open(member) as stream:
            yield stream
        return
    # The zip has exactly one member, so no member name (which unzip reads as a
    # wildcard pattern) is needed.
    with subprocess.Popen(
        ["unzip", "-p", str(zip_path)], stdout=subprocess.PIPE
    ) as proc:
        yield proc.stdout
    # unzip still writes every byte when the CRC check fails, so only its exit code
    # tells a good member from a corrupt one.
    if proc.returncode:
        raise RuntimeError(
            f"unzip failed on {zip_path} with exit code {proc.returncode}"
        )


def _hashing(lines: Iterable[bytes], sha: hashlib._Hash) -> Iterator[bytes]:
    for line in lines:
        sha.update(line)
        yield line


def _write_batches(
    records: Iterator[tuple[list[str], str]],
    header: list[str],
    con: duckdb.DuckDBPyConnection,
    work: Path,
) -> tuple[int, list[str]]:
    """Write good rows to Parquet parts of BATCH_ROWS rows and bad rows to rejects.csv."""
    columns = {"row_number": "BIGINT"} | dict.fromkeys(header, "VARCHAR")
    rows_read = 0
    parts: list[str] = []
    with (work / "rejects.csv").open("w", encoding="utf-8", newline="") as rf:
        rejects = csv.writer(rf, **_CSV_OUT)
        exhausted = False
        while not exhausted:
            batch = work / "batch.csv"
            written = 0
            with batch.open("w", encoding="utf-8", newline="") as bf:
                rows = csv.writer(bf, **_CSV_OUT)
                for fields, raw_text in records:
                    rows_read += 1
                    if len(fields) != len(header):
                        reason = f"expected {len(header)} fields, got {len(fields)}"
                        rejects.writerow([rows_read, raw_text.rstrip("\r\n"), reason])
                        continue
                    rows.writerow([rows_read, *fields])
                    written += 1
                    if written == BATCH_ROWS:
                        break
                else:
                    exhausted = True
            parts.append(str(work / f"part-{len(parts):05d}.parquet"))
            con.execute(
                f"COPY (SELECT * FROM {_READ_CSV}) TO ? ({_PARQUET})",
                [str(batch), columns, parts[-1]],
            )
    return rows_read, parts


def _load_member(
    zip_path: Path,
    zf: zipfile.ZipFile,
    member: zipfile.ZipInfo,
    container_sha256: str,
    bronze_dir: Path,
    source_url: str,
) -> LoadResult:
    log.info("Loading %s (%d bytes)", member.filename, member.file_size)
    bronze_dir.mkdir(parents=True, exist_ok=True)
    # Same filesystem as the outputs, so os.replace is atomic and a crash leaves
    # only this hidden directory, never a half-written output.
    work = Path(tempfile.mkdtemp(prefix=".oscar1-", dir=bronze_dir))
    try:
        with (
            open_member(zip_path, zf, member) as stream,
            duckdb.connect(
                config=_DUCKDB_CONFIG | {"temp_directory": str(work)}
            ) as con,
        ):
            sha = hashlib.sha256()
            records = iter_records(_hashing(stream, sha))
            header = next(records, ([], ""))[0]
            if not header or len({*header, "file_id", "row_number"}) != len(header) + 2:
                raise ValueError(
                    f"Missing, duplicate or reserved column names: {header}"
                )
            rows_read, parts = _write_batches(records, header, con, work)
            file_id = sha.hexdigest()

            (rows_loaded,) = con.execute(
                f"""COPY (SELECT ?::VARCHAR AS file_id, * FROM read_parquet(?))
                TO ? ({_PARQUET})""",
                [file_id, parts, str(work / "oscar1_raw.parquet")],
            ).fetchone()
            (rows_rejected,) = con.execute(
                f"COPY (SELECT ?::VARCHAR AS file_id, * FROM {_READ_CSV}) TO ? ({_PARQUET})",
                [
                    file_id,
                    str(work / "rejects.csv"),
                    _REJECT_COLUMNS,
                    str(work / "rejects.parquet"),
                ],
            ).fetchone()
            if rows_read != rows_loaded + rows_rejected:
                raise RuntimeError(
                    f"Rows not conserved: read {rows_read}, "
                    f"loaded {rows_loaded}, rejected {rows_rejected}"
                )

            con.execute(
                f"""COPY (SELECT
                    ?::VARCHAR AS file_id,
                    ?::VARCHAR AS container_sha256,
                    ?::VARCHAR AS source_url,
                    NULL::VARCHAR AS gov_uk_path,
                    ?::VARCHAR AS source_era,
                    ?::VARCHAR AS zip_member,
                    NULL::VARCHAR AS title,
                    NULL::VARCHAR AS content_type,
                    ?::BIGINT AS bytes,
                    NULL::TIMESTAMPTZ AS downloaded_at,
                    ?::BIGINT AS rows_read,
                    ?::BIGINT AS rows_loaded,
                    ?::BIGINT AS rows_rejected,
                    ?::VARCHAR AS parse_status,
                    ?::VARCHAR AS parser_version,
                    NULL::VARCHAR AS return_label,
                    now() AS loaded_at
                ) TO ? ({_PARQUET})""",
                [
                    file_id,
                    container_sha256,
                    source_url,
                    SOURCE_ERA,
                    member.filename,
                    member.file_size,
                    rows_read,
                    rows_loaded,
                    rows_rejected,
                    "loaded_with_rejects" if rows_rejected else "loaded",
                    PARSER_VERSION,
                    str(work / "source_file.parquet"),
                ],
            )

        for table in _TABLES:
            target = _output(bronze_dir, table, file_id)
            target.parent.mkdir(exist_ok=True)
            os.replace(work / f"{table}.parquet", target)
    finally:
        shutil.rmtree(work, ignore_errors=True)

    log.info(
        "Loaded %s: read %d, loaded %d, rejected %d",
        file_id,
        rows_read,
        rows_loaded,
        rows_rejected,
    )
    return LoadResult(file_id, rows_read, rows_loaded, rows_rejected, skipped=False)


def main(argv: list[str] | None = None) -> None:
    """Command-line entry point: load one OSCAR I zip into bronze."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("zip_path", type=Path, help="OSCAR I extract zip")
    parser.add_argument("--source-url", required=True, help="URL the zip came from")
    parser.add_argument("--bronze-dir", type=Path, default=DEFAULT_BRONZE_DIR)
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    load_oscar1_zip(args.zip_path, args.bronze_dir, args.source_url)


if __name__ == "__main__":
    main()
