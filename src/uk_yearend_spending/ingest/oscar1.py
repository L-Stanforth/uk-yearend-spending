"""Load an HM Treasury OSCAR I extract zip into bronze Parquet.

Each zip holds one pipe-delimited, cp1252 text file of about 3 GB. It is streamed
straight to Parquet, never held in memory or extracted to disk whole. Every source
column stays as text. Members compressed with Deflate64, which Windows uses for files
over 2 GB and zipfile can't read, stream through Info-ZIP unzip instead. Outputs are
keyed by file_id, the sha256 of the member's bytes:

    oscar1_raw/<file_id>.parquet   every well-formed row, plus file_id and row_number
    rejects/<file_id>.parquet      rows whose field count doesn't match the header
    source_file/<file_id>.parquet  one manifest row with lineage and row counts

load_records, which writes those outputs, is shared with the in-year loader (oscar2.py).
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
from contextlib import AbstractContextManager, contextmanager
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

# (fields, raw_text) per source record, header first.
Records = Iterator[tuple[list[str], str]]

_RESERVED = {"file_id", "return_code", "row_number"}

# Parsed rows are written in batches with _CSV_OUT and read back by DuckDB with
# _READ_CSV. Every field is quoted and quoted nulls are off, so an empty source
# field stays an empty string rather than becoming NULL.
_CSV_OUT = {"delimiter": "|", "quoting": csv.QUOTE_ALL, "lineterminator": "\n"}
# new_line is set, not detected: a CR inside a field (£25k descriptions) would be taken
# for the line ending.
_READ_CSV = """read_csv(?, delim = '|', quote = '"', escape = '"', header = false,
    auto_detect = false, strict_mode = true, allow_quoted_nulls = false,
    new_line = '\\n', columns = ?)"""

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


def iter_records(lines: Iterable[bytes], delimiter: str = "|") -> Records:
    """Parse cp1252 delimited lines (OSCAR I's are pipes) into records, header first.

    A quoted field can hold a line break, so one record can span several lines;
    raw_text is the record's exact source text.
    """
    consumed: list[str] = []

    def decoded() -> Iterator[str]:
        for line in lines:
            text = line.decode(ENCODING)
            consumed.append(text)
            yield text

    for fields in csv.reader(decoded(), delimiter=delimiter):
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
        sha = hashlib.sha256()
        result = load_records(
            member_records(zip_path, zf, member, sha),
            sha,
            bronze_dir,
            era=SOURCE_ERA,
            parser_version=PARSER_VERSION,
            source_url=source_url,
            container_sha256=container_sha256,
            zip_member=member.filename,
            source_bytes=member.file_size,
        )
    remove_superseded(bronze_dir, SOURCE_ERA, source_url, {result.file_id})
    return result


# £25k lines name suppliers, some of them people, so their rejects stay out of the
# published rejects table (ADR 0007).
_REJECTS_TABLE = {"spend_line": "spend_reject"}


def _tables(era: str) -> tuple[str, str, str]:
    # The manifest is last: it is written last and removed last, so its presence
    # means the other two outputs are complete.
    return (f"{era}_raw", _REJECTS_TABLE.get(era, "rejects"), "source_file")


def _output(bronze_dir: Path, table: str, file_id: str) -> Path:
    return bronze_dir / table / f"{file_id}.parquet"


def _manifest_rows(
    bronze_dir: Path, where: str, params: list, file_id: str = "*"
) -> list[tuple]:
    folder = bronze_dir / "source_file"
    if not any(folder.glob(f"{file_id}.parquet")):
        return []
    with duckdb.connect() as con:
        return con.execute(
            f"""SELECT file_id, rows_read, rows_loaded, rows_rejected
            FROM read_parquet(?) WHERE {where}""",
            [str(folder / f"{file_id}.parquet"), *params],
        ).fetchall()


def _already_loaded(
    bronze_dir: Path,
    era: str,
    parser_version: str,
    container_sha256: str,
    zip_member: str | None,
) -> LoadResult | None:
    rows = _manifest_rows(
        bronze_dir,
        """source_era = ? AND parser_version = ? AND container_sha256 = ?
        AND zip_member IS NOT DISTINCT FROM ?""",
        [era, parser_version, container_sha256, zip_member],
        # A file outside a zip is keyed by its own sha256, so only its manifest is read
        # (reading all 2,800 for every £25k file made a rerun take ten minutes).
        container_sha256 if zip_member is None else "*",
    )
    if not rows or not all(
        _output(bronze_dir, t, rows[0][0]).exists() for t in _tables(era)
    ):
        return None
    log.info("Already in bronze, skipping: %s", rows[0][0])
    return LoadResult(*rows[0], skipped=True)


def remove_superseded(
    bronze_dir: Path, era: str, source_url: str, keep: set[str]
) -> None:
    """Remove every file loaded from source_url whose file_id isn't in keep.

    Called once all of a download's files are loaded, so a re-published download
    replaces its earlier version in bronze, including members it no longer has.
    """
    # shortcut: reads every manifest (0.14 s at 2,800 files, so a £25k rerun that loads
    # nothing takes 7.5 min); keep one manifest index if reruns become routine.
    for old_id, *_ in _manifest_rows(bronze_dir, "source_url = ?", [source_url]):
        if old_id in keep:
            continue
        log.info("Removing superseded file %s", old_id)
        for table in _tables(era):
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
    # unzip reads a member name as a wildcard pattern, so it is given none and streams
    # every member, which is only this one when the zip has no other.
    if len(zf.infolist()) != 1:
        raise ValueError(f"{zip_path}: Deflate64 is only read from one-member zips")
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


@contextmanager
def member_records(
    zip_path: Path,
    zf: zipfile.ZipFile,
    member: zipfile.ZipInfo,
    sha: hashlib._Hash,
    delimiter: str = "|",
) -> Iterator[Records]:
    """Parse a zip member into records, adding every byte read to sha."""
    with open_member(zip_path, zf, member) as stream:
        yield iter_records(_hashing(stream, sha), delimiter)


def _hashing(lines: Iterable[bytes], sha: hashlib._Hash) -> Iterator[bytes]:
    for line in lines:
        sha.update(line)
        yield line


def _write_batches(
    records: Records,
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


def load_records(
    records: AbstractContextManager[Records],
    sha: hashlib._Hash,
    bronze_dir: Path,
    *,
    era: str,
    parser_version: str,
    source_url: str,
    container_sha256: str,
    zip_member: str | None,
    source_bytes: int,
    return_code: str | None = None,
) -> LoadResult:
    """Write one source file's records into bronze as <era>_raw, rejects and a manifest.

    records yields the header first, then every row. Once they are exhausted, sha must
    have seen every source byte: its digest is the file_id. Nothing is read when bronze
    already holds this file at this parser version. The outputs are moved into place
    only after the records context has closed cleanly and rows are conserved. A
    return_code is added to every raw row after file_id and kept as the manifest's
    return_label.
    """
    skipped = _already_loaded(
        bronze_dir, era, parser_version, container_sha256, zip_member
    )
    if skipped:
        return skipped
    log.info("Loading %s (%d bytes)", zip_member or source_url, source_bytes)
    tables = _tables(era)
    constants = {"return_code": return_code} if return_code else {}
    bronze_dir.mkdir(parents=True, exist_ok=True)
    # Same filesystem as the outputs, so os.replace is atomic and a crash leaves
    # only this hidden directory, never a half-written output.
    work = Path(tempfile.mkdtemp(prefix=f".{era}-", dir=bronze_dir))
    try:
        with (
            records as rows,
            duckdb.connect(
                config=_DUCKDB_CONFIG | {"temp_directory": str(work)}
            ) as con,
        ):
            header = next(rows, ([], ""))[0]
            if not header or len({*header, *_RESERVED}) != len(header) + len(_RESERVED):
                raise ValueError(
                    f"Missing, duplicate or reserved column names: {header}"
                )
            rows_read, parts = _write_batches(rows, header, con, work)
            file_id = sha.hexdigest()

            prefix = {"file_id": file_id} | constants
            (rows_loaded,) = con.execute(
                f"""COPY (SELECT {", ".join(f"?::VARCHAR AS {c}" for c in prefix)}, *
                FROM read_parquet(?)) TO ? ({_PARQUET})""",
                [*prefix.values(), parts, str(work / f"{tables[0]}.parquet")],
            ).fetchone()
            (rows_rejected,) = con.execute(
                f"COPY (SELECT ?::VARCHAR AS file_id, * FROM {_READ_CSV}) TO ? ({_PARQUET})",
                [
                    file_id,
                    str(work / "rejects.csv"),
                    _REJECT_COLUMNS,
                    str(work / f"{tables[1]}.parquet"),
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
                    ?::VARCHAR AS return_label,
                    now() AS loaded_at
                ) TO ? ({_PARQUET})""",
                [
                    file_id,
                    container_sha256,
                    source_url,
                    era,
                    zip_member,
                    source_bytes,
                    rows_read,
                    rows_loaded,
                    rows_rejected,
                    "loaded_with_rejects" if rows_rejected else "loaded",
                    parser_version,
                    return_code,
                    str(work / "source_file.parquet"),
                ],
            )

        for table in tables:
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
