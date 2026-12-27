import json
from pathlib import Path

import pytest
from dbt.cli.main import dbtRunner

from uk_yearend_spending.kpi_meta import (
    NOT_YET_BUILT,
    built_kpis,
    check,
    main,
    parse_catalogue,
)

REPO = Path(__file__).parents[1]
DOC = """\
# KPI definitions

K99 is mentioned in prose and K98 in a list, neither in a catalogue table.

| Metrics | Years |
|---|---|
| K01–K08, K19–K22, K28 | FY 2016-17 – 2025-26 |
| K97 | Seeded years only |

| ID | Metric | Q |
|---|---|---|
| K01 | Monthly controllable spend | 1 |
| K03b | March index, first-reported March | 1 |

| ID | Metric | Target |
|---|---|---|
| K23 | £25k coverage | 100% |
| — | Status fallback use | Listed |
"""


def column(name: str, kpi: object, where: str = "config") -> dict:
    meta = {"kpi": kpi}
    if where == "config":
        return {"name": name, "meta": meta, "config": {"meta": meta}}
    return {"name": name, "meta": meta}


def manifest(*nodes: dict) -> dict:
    return {"nodes": {f"{n['resource_type']}.p.{n['name']}": n for n in nodes}}


def model(name: str, *columns: dict, resource_type: str = "model") -> dict:
    return {
        "name": name,
        "resource_type": resource_type,
        "columns": {c["name"]: c for c in columns},
    }


def test_parse_catalogue_reads_only_ids_heading_rows_of_id_tables() -> None:
    assert parse_catalogue(DOC) == {"K01", "K03b", "K23"}


def test_built_kpis_reads_model_column_meta_in_either_place() -> None:
    built = built_kpis(
        manifest(
            model(
                "mart_phasing",
                column("apr_gbp", "K01"),
                column("march_index", ["K03", "K31"], where="meta"),
                {"name": "group_code", "meta": {}, "config": {"meta": {}}},
            ),
            model("mart_k24", column("oscar_gbp", "K24")),
            model("k24_seed", column("amount", "K99"), resource_type="seed"),
        )
    )

    assert built == {
        "K01": [("mart_phasing", "apr_gbp")],
        "K03": [("mart_phasing", "march_index")],
        "K31": [("mart_phasing", "march_index")],
        "K24": [("mart_k24", "oscar_gbp")],
    }


def test_check_passes_when_catalogue_meta_and_pending_agree() -> None:
    built = {"K01": [("mart_phasing", "apr_gbp")]}

    assert check({"K01", "K23"}, built, frozenset({"K23"})) == []


@pytest.mark.parametrize(
    ("catalogue", "built", "pending", "named"),
    [
        # (a) tagged in meta but not in the catalogue
        ({"K01"}, {"K01": [], "K99": [("mart_x", "col_y")]}, set(), ["K99", "mart_x.col_y"]),
        # (b) in the catalogue, neither built nor pending
        ({"K01", "K02"}, {"K01": []}, set(), ["K02"]),
        # (c) built and still pending, so the list has to shrink
        ({"K01"}, {"K01": [("mart_phasing", "apr_gbp")]}, {"K01"}, ["K01"]),
        # (d) pending but not in the catalogue
        ({"K01"}, {"K01": []}, {"K98"}, ["K98"]),
    ],
)  # fmt: skip
def test_check_names_each_mismatch(catalogue, built, pending, named) -> None:
    (error,) = check(catalogue, built, frozenset(pending))

    assert all(name in error for name in named)


def test_cli_fails_when_meta_and_catalogue_disagree(tmp_path: Path) -> None:
    doc = tmp_path / "03.md"
    doc.write_text(DOC)
    manifest_path = tmp_path / "manifest.json"
    manifest_path.write_text(json.dumps(manifest(model("m", column("c", "K01")))))

    assert main(["--doc", str(doc), "--manifest", str(manifest_path)]) == 1


def test_real_meta_matches_doc_03(tmp_path: Path, monkeypatch) -> None:
    # parse never opens the warehouse, but point it away from data/ in case it does
    monkeypatch.setenv("DBT_DUCKDB_PATH", str(tmp_path / "warehouse.duckdb"))
    result = dbtRunner().invoke(
        [
            "parse",
            "--project-dir", str(REPO / "dbt"),
            "--profiles-dir", str(REPO / "dbt"),
            "--target-path", str(tmp_path / "target"),
            "--log-path", str(tmp_path / "logs"),
        ]
    )  # fmt: skip
    assert result.success

    catalogue = parse_catalogue(
        (REPO / "docs/design/03-kpi-definitions.md").read_text(encoding="utf-8")
    )
    built = built_kpis(json.loads((tmp_path / "target/manifest.json").read_text()))

    assert check(catalogue, built, NOT_YET_BUILT) == []
