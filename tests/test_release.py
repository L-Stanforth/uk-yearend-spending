import csv
import hashlib
from pathlib import Path

import duckdb
import pytest

from uk_yearend_spending import release
from uk_yearend_spending.release import build_release, check_release, read_allowlist

TAG = "data-2026-11"
ALLOWLIST = [
    ("bronze", "oscar1_raw", "publish"),
    ("bronze", "spend_line_raw", "never"),
    ("warehouse", "mart_phasing", "publish"),
    ("warehouse", "stg_oscar", "rebuild"),
    ("warehouse", "dim_supplier", "never"),
]


@pytest.fixture
def paths(tmp_path: Path) -> dict[str, Path]:
    """A small built project: two bronze files, a mart, a view and an allowlist."""
    bronze = tmp_path / "bronze"
    (bronze / "oscar1_raw").mkdir(parents=True)
    for name, rows in (("a", 3), ("b", 2)):
        duckdb.execute(
            "COPY (SELECT range AS amount FROM range(?)) TO ? (FORMAT parquet)",
            [rows, str(bronze / "oscar1_raw" / f"{name}.parquet")],
        )
    warehouse = tmp_path / "warehouse.duckdb"
    with duckdb.connect(str(warehouse)) as con:
        con.execute("CREATE TABLE mart_phasing AS SELECT range AS fy FROM range(4)")
        con.execute("CREATE VIEW stg_oscar AS SELECT 1 AS amount")
    allowlist = tmp_path / "allowlist.csv"
    write_allowlist(allowlist, ALLOWLIST)
    return {
        "bronze_dir": bronze,
        "warehouse": warehouse,
        "release_dir": tmp_path / "release",
        "allowlist_path": allowlist,
    }


def write_allowlist(path: Path, rows: list[tuple[str, str, str]]) -> None:
    with path.open("w", newline="") as f:
        writer = csv.writer(f)
        writer.writerow(["layer", "name", "decision", "note"])
        writer.writerows((*row, "") for row in rows)


def manifest(target: Path) -> dict[str, dict[str, str]]:
    with (target / "manifest.csv").open(newline="") as f:
        return {row["file"]: row for row in csv.DictReader(f)}


def files(root: Path) -> set[str]:
    return {p.relative_to(root).as_posix() for p in root.rglob("*") if p.is_file()}


def test_builds_tree_and_manifest(paths: dict[str, Path]) -> None:
    target = build_release(TAG, **paths)

    assert target == paths["release_dir"] / TAG
    assert files(paths["release_dir"]) == {
        f"{TAG}/manifest.csv",
        f"{TAG}/bronze__oscar1_raw__a.parquet",
        f"{TAG}/bronze__oscar1_raw__b.parquet",
        f"{TAG}/warehouse__mart_phasing.parquet",
    }
    source = paths["bronze_dir"] / "oscar1_raw" / "a.parquet"
    assert (
        target / "bronze__oscar1_raw__a.parquet"
    ).read_bytes() == source.read_bytes()
    assert duckdb.execute(
        "SELECT fy FROM read_parquet(?) ORDER BY fy",
        [str(target / "warehouse__mart_phasing.parquet")],
    ).fetchall() == [(0,), (1,), (2,), (3,)]

    rows = manifest(target)
    assert {file: rows[file]["rows"] for file in rows} == {
        "bronze__oscar1_raw__a.parquet": "3",
        "bronze__oscar1_raw__b.parquet": "2",
        "warehouse__mart_phasing.parquet": "4",
    }
    for file, row in rows.items():
        data = (target / file).read_bytes()
        assert row["sha256"] == hashlib.sha256(data).hexdigest()
        assert row["bytes"] == str(len(data))
    assert rows["warehouse__mart_phasing.parquet"]["layer"] == "warehouse"
    assert rows["warehouse__mart_phasing.parquet"]["name"] == "mart_phasing"


@pytest.mark.parametrize("layer", ["bronze", "warehouse"])
def test_unlisted_relation_fails_and_leaves_no_release(
    paths: dict[str, Path], layer: str
) -> None:
    if layer == "bronze":
        (paths["bronze_dir"] / "oscar_quarterly_raw").mkdir()
    else:
        with duckdb.connect(str(paths["warehouse"])) as con:
            con.execute("CREATE TABLE oscar_quarterly_raw AS SELECT 1 AS amount")

    with pytest.raises(ValueError, match="oscar_quarterly_raw"):
        build_release(TAG, **paths)
    assert not paths["release_dir"].exists()


def test_never_relations_present_are_not_shipped(paths: dict[str, Path]) -> None:
    (paths["bronze_dir"] / "spend_line_raw").mkdir()
    duckdb.execute(
        "COPY (SELECT 'Acme Ltd' AS supplier) TO ? (FORMAT parquet)",
        [str(paths["bronze_dir"] / "spend_line_raw" / "s.parquet")],
    )
    with duckdb.connect(str(paths["warehouse"])) as con:
        con.execute("CREATE TABLE dim_supplier AS SELECT 'Acme Ltd' AS supplier")

    target = build_release(TAG, **paths)

    shipped = files(target)
    assert not any("spend_line_raw" in f or "dim_supplier" in f for f in shipped)
    assert {row["name"] for row in manifest(target).values()} == {
        "oscar1_raw",
        "mart_phasing",
    }


@pytest.mark.parametrize(
    ("layer", "name"), [("warehouse", "mart_phasing"), ("bronze", "oscar1_raw")]
)
def test_rebuild_on_a_table_or_bronze_folder_is_rejected(
    paths: dict[str, Path], layer: str, name: str
) -> None:
    rows = [row for row in ALLOWLIST if row[:2] != (layer, name)]
    write_allowlist(paths["allowlist_path"], [*rows, (layer, name, "rebuild")])

    with pytest.raises(ValueError, match=name):
        build_release(TAG, **paths)
    assert not (paths["release_dir"] / TAG).exists()


def test_existing_tag_fails_without_changing_it(paths: dict[str, Path]) -> None:
    existing = paths["release_dir"] / TAG
    existing.mkdir(parents=True)
    (existing / "manifest.csv").write_text("earlier release\n")

    with pytest.raises(FileExistsError):
        build_release(TAG, **paths)
    assert files(existing) == {"manifest.csv"}
    assert (existing / "manifest.csv").read_text() == "earlier release\n"


def test_revision_tag_builds_beside_the_original(paths: dict[str, Path]) -> None:
    existing = paths["release_dir"] / TAG
    existing.mkdir(parents=True)
    (existing / "manifest.csv").write_text("earlier release\n")

    release = build_release(f"{TAG}-r2", **paths)

    assert release == paths["release_dir"] / f"{TAG}-r2"
    assert (release / "manifest.csv").is_file()
    assert (existing / "manifest.csv").read_text() == "earlier release\n"


@pytest.mark.parametrize(
    "tag",
    [
        "2026-11",
        "data-2026-1",
        "data-2026-11-a",
        "data-2026-11-r0",
        "data-2026-11-r1",
        "data-2026-11-r02",
        "../data-2026-11",
        "v1",
    ],
)
def test_bad_tag_fails(paths: dict[str, Path], tag: str) -> None:
    with pytest.raises(ValueError, match="Tag"):
        build_release(tag, **paths)
    assert not paths["release_dir"].exists()


@pytest.mark.parametrize(
    "rows",
    [
        [("bronze", "oscar1_raw", "publish"), ("bronze", "oscar1_raw", "never")],
        [("bronze", "oscar1_raw", "ship")],
        [("silver", "oscar1_raw", "publish")],
    ],
    ids=["duplicate", "unknown decision", "unknown layer"],
)
def test_malformed_allowlist_is_rejected(
    tmp_path: Path, rows: list[tuple[str, str, str]]
) -> None:
    path = tmp_path / "allowlist.csv"
    write_allowlist(path, rows)

    with pytest.raises(ValueError, match="oscar1_raw"):
        read_allowlist(path)


def test_committed_allowlist_is_well_formed() -> None:
    path = Path(__file__).parents[1] / "release/allowlist.csv"
    allowlist = read_allowlist(path)
    for name in ("spend_line_raw", "stg_spend_line", "dim_supplier", "fct_spend_line"):
        assert allowlist["warehouse", name] == "never"


def test_scan_catches_a_stray_file(paths: dict[str, Path]) -> None:
    target = build_release(TAG, **paths)
    allowlist = read_allowlist(paths["allowlist_path"])
    (target / "bronze__oscar1_raw__stray.parquet").write_bytes(b"not listed")

    with pytest.raises(ValueError, match="stray.parquet"):
        check_release(target, allowlist)


def test_scan_catches_a_changed_file(paths: dict[str, Path]) -> None:
    target = build_release(TAG, **paths)
    allowlist = read_allowlist(paths["allowlist_path"])
    (target / "warehouse__mart_phasing.parquet").write_bytes(b"changed")

    with pytest.raises(ValueError, match="mart_phasing.parquet"):
        check_release(target, allowlist)


def test_scan_catches_a_relation_no_longer_published(paths: dict[str, Path]) -> None:
    target = build_release(TAG, **paths)
    allowlist = read_allowlist(paths["allowlist_path"])

    with pytest.raises(ValueError, match="mart_phasing"):
        check_release(target, allowlist | {("warehouse", "mart_phasing"): "never"})


def test_scan_catches_a_file_too_big_for_a_release_asset(
    paths: dict[str, Path], monkeypatch: pytest.MonkeyPatch
) -> None:
    target = build_release(TAG, **paths)
    allowlist = read_allowlist(paths["allowlist_path"])
    monkeypatch.setattr(release, "MAX_ASSET_BYTES", 10)

    with pytest.raises(ValueError, match="mart_phasing.parquet"):
        check_release(target, allowlist)
