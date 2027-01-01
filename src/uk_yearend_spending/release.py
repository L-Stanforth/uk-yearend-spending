"""Package the built data as a tagged data release (ADR 0007), guarded by test T5.

Every bronze folder and every warehouse table or view must be listed in
release/allowlist.csv, or the build fails. publish relations are shipped, rebuild
relations (dbt views over bronze) are left out because dbt rebuilds them, and never
relations (supplier-level or £25k line-level data) are left out and logged. The release
is built in a hidden folder beside the target and renamed into place only after a scan
of every written file passes, so data/release/<tag>/ is either complete or absent. The
scan also refuses any file with a £25k supplier or line column (ADR 0032):

    <tag>/bronze__<name>__<file>.parquet   bronze files, copied byte for byte
    <tag>/bronze__source_file.parquet       the load manifest, one row per file, as one file
    <tag>/warehouse__<name>.parquet         warehouse tables and views, as Parquet
    <tag>/manifest.csv                      layer, name, file, rows, bytes, sha256

The folder is flat because GitHub release assets are: it is the upload as it stands.

Releases are immutable: an existing tag is never overwritten.

    uv run python -m uk_yearend_spending.release --tag data-2026-11
"""

import argparse
import csv
import functools
import hashlib
import logging
import os
import re
import shutil
import tempfile
from pathlib import Path

import duckdb

DEFAULT_BRONZE_DIR = Path("data/bronze")
DEFAULT_WAREHOUSE = Path("data/warehouse.duckdb")
DEFAULT_RELEASE_DIR = Path("data/release")
DEFAULT_ALLOWLIST = Path("release/allowlist.csv")
# Named after the November OSCAR release the data comes from; -r2, -r3, ... rebuilds it (ADR 0026)
TAG = re.compile(r"data-\d{4}-\d{2}(-r([2-9]|[1-9]\d+))?")
LAYERS = {"bronze", "warehouse"}
DECISIONS = {"publish", "rebuild", "never"}
ALLOWLIST_COLUMNS = ["layer", "name", "decision", "note"]
MANIFEST = "manifest.csv"
MANIFEST_COLUMNS = ["layer", "name", "file", "rows", "bytes", "sha256"]
# GitHub caps each release asset at 2 GiB; a decimal 2 GB leaves some headroom
MAX_ASSET_BYTES = 2_000_000_000
# GitHub allows up to 1000 assets in one release
MAX_ASSETS = 1000
# £25k columns that only supplier or line-level data has (spend25k_header_aliases), and the
# names silver derives from them; matched whole and ignoring case (ADR 0032)
LINE_LEVEL_COLUMNS = frozenset(
    {
        "supplier", "supplier_norm", "supplier_postcode", "supplier_type",
        "transaction_number", "contract_number", "project_code", "description",
        "expense_type", "expense_type_norm", "expenditure_type", "expense_area",
        "payment_date",
    }
)  # fmt: skip
LINE_LEVEL_PREFIXES = ("supplier_", "payee", "invoice")
# Bronze keeps each £25k file's own headers ("supplier name"), so every alias of those columns
# in the header seed is refused too, compared with spaces and punctuation as underscores
HEADER_ALIASES = Path(__file__).parents[2] / "dbt/seeds/spend25k_header_aliases.csv"
# The ONS guide's organisation names are published reference data; a £25k file's bare "name"
# column stays out through the allowlist and the file's other columns (ADR 0039)
PUBLIC_25K_ALIASES = frozenset({"name"})
# Bronze folders of one-row files, shipped as one file to stay under MAX_ASSETS (ADR 0032)
ONE_FILE_BRONZE = frozenset({"source_file"})

log = logging.getLogger(__name__)

Key = tuple[str, str]


def read_allowlist(path: Path) -> dict[Key, str]:
    """Read the allowlist into {(layer, name): decision}, rejecting malformed rows."""
    with path.open(newline="", encoding="utf-8") as f:
        reader = csv.DictReader(f)
        if reader.fieldnames != ALLOWLIST_COLUMNS:
            raise ValueError(f"{path}: columns must be {ALLOWLIST_COLUMNS}")
        allowlist: dict[Key, str] = {}
        for row in reader:
            key = (row["layer"], row["name"])
            if row["layer"] not in LAYERS or row["decision"] not in DECISIONS:
                raise ValueError(f"{path}: unknown layer or decision in {row}")
            if key in allowlist:
                raise ValueError(f"{path}: {key} is listed twice")
            allowlist[key] = row["decision"]
    return allowlist


def _discover(bronze_dir: Path, con: duckdb.DuckDBPyConnection) -> dict[Key, str]:
    """Every relation that could ship, as {(layer, name): kind}."""
    candidates = {
        ("bronze", path.name): "folder"
        for path in bronze_dir.iterdir()
        if path.is_dir()
    }
    # current_database() leaves out the system and temp catalogs
    for schema, table, kind in con.execute(
        """SELECT table_schema, table_name, table_type
        FROM information_schema.tables
        WHERE table_catalog = current_database()"""
    ).fetchall():
        name = table if schema == "main" else f"{schema}.{table}"
        candidates["warehouse", name] = kind
    return candidates


def _select(candidates: dict[Key, str], allowlist: dict[Key, str]) -> list[Key]:
    """Apply T5 to the candidates and return the relations to publish."""
    unlisted = sorted(key for key in candidates if key not in allowlist)
    if unlisted:
        raise ValueError(f"T5: not in the allowlist: {unlisted}")
    misused = sorted(
        key
        for key, kind in candidates.items()
        if allowlist[key] == "rebuild" and kind != "VIEW"
    )
    if misused:
        raise ValueError(f"T5: rebuild is only for warehouse views: {misused}")
    for key in sorted(candidates):
        if allowlist[key] == "never":
            log.warning("Leaving out %s/%s: never published", *key)
        elif allowlist[key] == "rebuild":
            log.info("Leaving out %s/%s: dbt rebuilds it", *key)
    return sorted(key for key in candidates if allowlist[key] == "publish")


def _sha256(path: Path) -> str:
    with path.open("rb") as f:
        return hashlib.file_digest(f, "sha256").hexdigest()


def _normalise(name: str) -> str:
    return re.sub(r"[^a-z0-9]+", "_", name.lower()).strip("_")


@functools.cache
def _line_level_names() -> frozenset[str]:
    with HEADER_ALIASES.open(newline="", encoding="utf-8") as f:
        aliases = {
            _normalise(row["alias"])
            for row in csv.DictReader(f)
            if row["canonical_column"] in LINE_LEVEL_COLUMNS
            and row["alias"] not in PUBLIC_25K_ALIASES
        }
    return frozenset(aliases | LINE_LEVEL_COLUMNS)


def _is_line_level(name: str) -> bool:
    """Whether a column name is one that only £25k supplier or line data has."""
    name = _normalise(name)
    return name in _line_level_names() or name.startswith(LINE_LEVEL_PREFIXES)


def _line_level_columns(path: Path) -> list[str]:
    """The columns of a Parquet file, nested fields included, that only £25k supplier
    or line data has."""
    names = duckdb.execute("SELECT name FROM parquet_schema(?)", [str(path)]).fetchall()
    return [name for (name,) in names if _is_line_level(name)]


def check_release(release: Path, allowlist: dict[Key, str]) -> None:
    """T5 on the written tree: every file is the manifest or a listed publish file.

    Raises ValueError naming every file that is unlisted, belongs to a relation the
    allowlist doesn't publish, doesn't match its sha256, has a supplier or £25k
    line-level column, is too big for a release asset, or is listed but missing,
    and when there are more files than a release can hold.
    """
    with (release / MANIFEST).open(newline="", encoding="utf-8") as f:
        listed = {row["file"]: row for row in csv.DictReader(f)}
    on_disk = {
        path.relative_to(release).as_posix(): path
        for path in release.rglob("*")
        if path.is_file()
    }
    problems = [f"{file}: listed but missing" for file in listed if file not in on_disk]
    if len(on_disk) > MAX_ASSETS:
        problems.append(f"{len(on_disk)} files, over {MAX_ASSETS} release assets")
    for file, path in sorted(on_disk.items()):
        row = listed.get(file)
        if path.stat().st_size >= MAX_ASSET_BYTES:
            problems.append(f"{file}: over {MAX_ASSET_BYTES} bytes")
        if file == MANIFEST:
            continue
        if row is None:
            problems.append(f"{file}: not in the manifest")
        elif allowlist.get((row["layer"], row["name"])) != "publish":
            problems.append(f"{file}: {row['layer']}/{row['name']} is not publish")
        elif row["sha256"] != _sha256(path):
            problems.append(f"{file}: sha256 doesn't match the manifest")
        elif refused := _line_level_columns(path):
            problems.append(f"{file}: supplier or line-level columns {refused}")
    if problems:
        raise ValueError(f"T5: {problems}")


def _pack(
    layer: str, name: str, bronze_dir: Path, con: duckdb.DuckDBPyConnection, work: Path
) -> list[list]:
    """Write one relation into the work folder and return its manifest rows."""
    if layer == "bronze" and name in ONE_FILE_BRONZE:
        files = [work / f"bronze__{name}.parquet"]
        con.execute(
            "COPY (FROM read_parquet(?, union_by_name = true)) TO ?"
            " (FORMAT parquet, COMPRESSION zstd)",
            [str(bronze_dir / name / "*.parquet"), str(files[0])],
        )
    elif layer == "bronze":
        # The same glob dbt's bronze sources read
        files = []
        for source in sorted((bronze_dir / name).glob("*.parquet")):
            files.append(work / f"bronze__{name}__{source.name}")
            shutil.copyfile(source, files[-1])
    else:
        files = [work / f"warehouse__{name}.parquet"]
        relation = ".".join(
            '"' + part.replace('"', '""') + '"' for part in name.split(".")
        )
        con.execute(
            f"COPY (FROM {relation}) TO ? (FORMAT parquet, COMPRESSION zstd)",
            [str(files[0])],
        )
    rows = []
    for path in files:
        (count,) = con.execute(
            "SELECT num_rows FROM parquet_file_metadata(?)", [str(path)]
        ).fetchone()
        rows.append(
            [
                layer,
                name,
                path.relative_to(work).as_posix(),
                count,
                path.stat().st_size,
                _sha256(path),
            ]
        )
    log.info("Packed %s/%s: %d files", layer, name, len(files))
    return rows


def build_release(
    tag: str,
    bronze_dir: Path = DEFAULT_BRONZE_DIR,
    warehouse: Path = DEFAULT_WAREHOUSE,
    release_dir: Path = DEFAULT_RELEASE_DIR,
    allowlist_path: Path = DEFAULT_ALLOWLIST,
) -> Path:
    """Build release_dir/<tag>/ from the allowlisted relations and return its path."""
    if not TAG.fullmatch(tag):
        raise ValueError(f"Tag {tag!r} must look like data-YYYY-MM")
    allowlist = read_allowlist(allowlist_path)
    target = release_dir / tag
    if target.exists():
        raise FileExistsError(f"{target} already exists; releases are immutable")
    # Uncapped, packing peaked at 8 GB of memory; dbt's profile uses the same cap
    with duckdb.connect(
        str(warehouse), read_only=True, config={"memory_limit": "2GB"}
    ) as con:
        published = _select(_discover(bronze_dir, con), allowlist)
        release_dir.mkdir(parents=True, exist_ok=True)
        # Same parent as the target, so os.replace is atomic and a failed build
        # leaves nothing that looks like a release.
        work = Path(tempfile.mkdtemp(prefix=f".{tag}-", dir=release_dir))
        try:
            manifest = [
                row
                for layer, name in published
                for row in _pack(layer, name, bronze_dir, con, work)
            ]
            with (work / MANIFEST).open("w", newline="", encoding="utf-8") as f:
                csv.writer(f).writerows([MANIFEST_COLUMNS, *manifest])
            check_release(work, allowlist)
            os.replace(work, target)
        except BaseException:
            shutil.rmtree(work, ignore_errors=True)
            raise
    log.info(
        "Built %s: %d files, %d bytes",
        target,
        len(manifest),
        sum(row[4] for row in manifest),
    )
    return target


def main(argv: list[str] | None = None) -> None:
    """Command-line entry point: build one tagged data release."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--tag", required=True, help="for example data-2026-11 or data-2026-11-r2"
    )
    parser.add_argument("--bronze-dir", type=Path, default=DEFAULT_BRONZE_DIR)
    parser.add_argument("--warehouse", type=Path, default=DEFAULT_WAREHOUSE)
    parser.add_argument("--release-dir", type=Path, default=DEFAULT_RELEASE_DIR)
    parser.add_argument("--allowlist", type=Path, default=DEFAULT_ALLOWLIST)
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    build_release(
        args.tag, args.bronze_dir, args.warehouse, args.release_dir, args.allowlist
    )


if __name__ == "__main__":
    main()
