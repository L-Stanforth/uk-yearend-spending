import json
import shutil
from pathlib import Path

import duckdb
import pytest
from conftest import FixtureWarehouse

from uk_yearend_spending.semantic import check, ratio_kpis

REPO = Path(__file__).parents[1]
DOC04 = REPO / "docs/design/04-data-model.md"


def _made_up(key: str, column: str) -> str:
    """A value fixed by the row and the column, so a column shared by metrics agrees."""
    return f"1e6 * (1 + HASH({key} || '{column}') % 997)"


def test_ratio_kpis_reads_the_additivity_row() -> None:
    doc = (
        "| Kind | Metrics | Rule |\n|---|---|---|\n"
        "| Additive | K01, K04 | Sum |\n"
        "| Ratio of additive parts | K03, K03b, K11 %, K35 | Recompute |\n"
    )
    assert ratio_kpis(doc) == {"K03", "K03b", "K11", "K35"}


def test_ratio_kpis_needs_the_row() -> None:
    with pytest.raises(ValueError):
        ratio_kpis("| Additive | K01 | Sum |\n")


def test_every_kpi_metric_matches_its_mart_on_the_fixtures(
    fixture_warehouse: FixtureWarehouse,
) -> None:
    assert fixture_warehouse.dbt_success
    errors = check(
        REPO / "dbt",
        fixture_warehouse.target,
        fixture_warehouse.warehouse,
        DOC04.read_text(encoding="utf-8"),
    )
    assert errors == []


def test_every_kpi_metric_matches_synthetic_marts(
    fixture_warehouse: FixtureWarehouse, tmp_path: Path
) -> None:
    """The fixtures leave some ratios null on every row, so this fills each metric's
    numerator and denominator with made-up values and defines its ratio on about two
    rows in three, and puts about one row in three of the marts with is_included outside the
    scope: every metric then meets defined, undefined and excluded rows of every cost type."""
    assert fixture_warehouse.dbt_success
    # MetricFlow names tables "warehouse"."main"..., and DuckDB names a catalogue after its file
    warehouse = tmp_path / "warehouse.duckdb"
    shutil.copy2(fixture_warehouse.warehouse, warehouse)
    semantic = json.loads(
        (fixture_warehouse.target / "semantic_manifest.json").read_text()
    )
    entities = {
        sm["node_relation"]["alias"]: next(
            e for e in sm["entities"] if e["type"] == "primary"
        )
        for sm in semantic["semantic_models"]
    }
    metas = [
        m["config"]["meta"] for m in semantic["metrics"] if m["config"].get("meta")
    ]
    with duckdb.connect(str(warehouse)) as con:
        for meta in metas:
            model, key = meta["model"], entities[meta["model"]]["expr"]

            if "numerator" not in meta:
                con.execute(
                    f"UPDATE {model} SET {meta['column']} = {_made_up(key, meta['column'])}"
                )
                continue
            num, den = meta["numerator"], meta["denominator"]
            con.execute(
                f"UPDATE {model} SET {num} = {_made_up(key, num)}, {den} = {_made_up(key, den)}"
            )
            con.execute(
                f"UPDATE {model} SET {meta['column']} = CASE "
                f"WHEN HASH({key} || '{meta['column']}') % 3 > 0 THEN {num} / {den} END"
            )
        assert (
            con.sql("SELECT COUNT(k35_ratio) FROM mart_pay_accounts").fetchall()[0][0]
            > 0
        )
        # Some rows fall outside the scope, so a metric filter that leaves them in fails
        for model in ("mart_phasing", "mart_budget_outturn"):
            key = entities[model]["expr"]
            con.execute(f"UPDATE {model} SET is_included = HASH({key} || 'in') % 3 > 0")

    errors = check(
        REPO / "dbt",
        fixture_warehouse.target,
        warehouse,
        DOC04.read_text(encoding="utf-8"),
    )
    assert errors == []
