"""Check the MetricFlow metrics against the metric marts (ADR 0014, ADR 0020).

Each KPI metric's meta states what it must equal, apart from its MetricFlow definition:
`config: {meta: {kpi, model, column, rows, numerator, denominator}}`, where rows is a SQL
condition on the mart and numerator and denominator (ratios only) are mart columns. The
metric is queried through `mf query` twice and must match the mart, nulls included:
  - at its semantic model's primary entity (the mart's grain), against `column` on `rows`;
  - by financial year, against SUM(numerator) / SUM(denominator) over the rows of `rows`
    where `column` is defined (SUM(column) for a simple metric), so a pooled value is a
    ratio of sums over valid rows and nothing is counted twice.
Every built KPI that doc 04 lists as a ratio of additive parts must have such a metric.
Run `uv run dbt parse` in dbt/ first so target/ is current.

    uv run python -m uk_yearend_spending.semantic
"""

import argparse
import csv
import json
import logging
import math
import os
import re
import shutil
import subprocess
import sys
import tempfile
from collections import defaultdict
from pathlib import Path

import duckdb

from uk_yearend_spending.kpi_meta import KPI_ID, built_kpis

DEFAULT_DBT_DIR = Path("dbt")
DEFAULT_WAREHOUSE = Path("data/warehouse.duckdb")
DEFAULT_DOC = Path("docs/design/04-data-model.md")
RATIO_ROW = re.compile(r"^\| Ratio of additive parts \|([^|]*)\|", re.MULTILINE)
MF = Path(sys.executable).with_name("mf")

log = logging.getLogger(__name__)


def ratio_kpis(doc04: str) -> set[str]:
    """K-IDs in doc 04's additivity table row for ratios of additive parts."""
    match = RATIO_ROW.search(doc04)
    if match is None:
        raise ValueError("doc 04 has no 'Ratio of additive parts' row")
    return set(KPI_ID.findall(match.group(1)))


def _mf_query(
    metrics: list[str], group_by: str, project: Path, warehouse: Path
) -> dict[str, dict[str, float | None]]:
    """Run `mf query` grouped by one entity or dimension: {group key: {metric: value}}."""
    out = project / "query.csv"
    out.unlink(missing_ok=True)
    env = {
        **os.environ,
        "DBT_PROJECT_DIR": str(project),
        "DBT_PROFILES_DIR": str(project),
        "DBT_DUCKDB_PATH": str(warehouse),
    }
    result = subprocess.run(
        [
            MF,
            "query",
            "--metrics",
            ",".join(metrics),
            "--group-by",
            group_by,
            "--csv",
            out,
            "--quiet",
        ],
        cwd=project,
        env=env,
        capture_output=True,
        text=True,
        check=False,
    )
    # mf exits 0 even when the query fails, so the missing CSV is the signal
    if not out.exists():
        raise RuntimeError(
            f"mf query {metrics} failed:\n{result.stdout}\n{result.stderr}"
        )
    with out.open(newline="", encoding="utf-8") as handle:
        return {
            row[group_by]: {m: float(row[m]) if row[m] != "" else None for m in metrics}
            for row in csv.DictReader(handle)
        }


def _same(a: float | None, b: float | None) -> bool:
    if a is None or b is None:
        return a is None and b is None
    return math.isclose(a, b, rel_tol=1e-9, abs_tol=1e-9)


def _compare(
    errors: list[str], label: str, queried: dict, expected: dict, names: list[str]
) -> None:
    if queried.keys() != expected.keys():
        errors.append(
            f"{label}: mf returned {len(queried)} rows, the mart has {len(expected)}"
        )
    for key in sorted(queried.keys() & expected.keys()):
        for name in names:
            if not _same(queried[key][name], expected[key][name]):
                errors.append(
                    f"{name} at {key}: mf {queried[key][name]}, mart {expected[key][name]}"
                )


def _pooled_sql(meta: dict) -> str:
    """The expected pooled value of one metric, as a SQL aggregate over the mart's rows."""
    if "numerator" not in meta:
        return f"SUM({meta['column']})"
    defined = f"{meta['column']} IS NOT NULL"
    return (
        f"SUM(CASE WHEN {defined} THEN {meta['numerator']} END)"
        f" / NULLIF(SUM(CASE WHEN {defined} THEN {meta['denominator']} END), 0)"
    )


def check(dbt_dir: Path, target: Path, warehouse: Path, doc04: str) -> list[str]:
    """Every error found: missing metrics, failed queries and values that differ from the marts."""
    semantic = json.loads(
        (target / "semantic_manifest.json").read_text(encoding="utf-8")
    )
    manifest = json.loads((target / "manifest.json").read_text(encoding="utf-8"))
    errors: list[str] = []

    metrics = [
        m
        for m in semantic["metrics"]
        if (m.get("config") or {}).get("meta", {}).get("kpi")
    ]
    have = {m["config"]["meta"]["kpi"] for m in metrics}
    for kpi in sorted((ratio_kpis(doc04) & built_kpis(manifest).keys()) - have):
        errors.append(f"{kpi} is a built ratio KPI with no MetricFlow metric")

    entities = {
        sm["node_relation"]["alias"]: next(
            e for e in sm["entities"] if e["type"] == "primary"
        )
        for sm in semantic["semantic_models"]
    }
    # Doc 03's scope is the included groups: a mart that holds others must be filtered (ADR 0040)
    scoped = {
        sm["node_relation"]["alias"]
        for sm in semantic["semantic_models"]
        if any(d["name"] == "is_included" for d in sm["dimensions"])
    }
    # One mf call per mart and row set: one call can't mix semantic models
    groups: dict[tuple[str, str], list[dict]] = defaultdict(list)
    for metric in metrics:
        meta = metric["config"]["meta"]
        if meta["model"] in scoped and "is_included" not in meta.get("rows", ""):
            errors.append(
                f"{metric['name']}: {meta['model']} holds groups outside the scope,"
                " but the metric's rows don't filter on is_included"
            )
        groups[(meta["model"], meta.get("rows", "TRUE"))].append(metric)

    with tempfile.TemporaryDirectory() as tmp:
        project = Path(tmp)
        for name in ("dbt_project.yml", "profiles.yml"):
            shutil.copy2(dbt_dir / name, project / name)
        (project / "target").mkdir()
        shutil.copy2(target / "semantic_manifest.json", project / "target")

        for (model, rows), group in sorted(groups.items()):
            entity = entities[model]
            names = [m["name"] for m in group]
            metas = [m["config"]["meta"] for m in group]
            label = f"{model} where {rows}"
            try:
                by_row = _mf_query(names, entity["name"], project, warehouse)
                by_year = _mf_query(names, "metric_time__day", project, warehouse)
            except RuntimeError as error:
                errors.append(str(error))
                continue
            columns = ", ".join(meta["column"] for meta in metas)
            pooled = ", ".join(_pooled_sql(meta) for meta in metas)
            with duckdb.connect(str(warehouse), read_only=True) as con:
                mart_rows = con.sql(
                    f"SELECT {entity['expr']}, {columns} FROM {model} WHERE {rows}"
                ).fetchall()
                mart_years = con.sql(
                    f"SELECT LEFT(fy, 4), {pooled} FROM {model} WHERE {rows} GROUP BY ALL"
                ).fetchall()
            _compare(
                errors,
                label,
                by_row,
                {k: dict(zip(names, v, strict=True)) for k, *v in mart_rows},
                names,
            )
            _compare(
                errors,
                f"{label}, pooled by FY",
                {key[:4]: values for key, values in by_year.items()},
                {k: dict(zip(names, v, strict=True)) for k, *v in mart_years},
                names,
            )
    return errors


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point: 0 when every metric matches its mart, 1 otherwise."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--dbt-dir", type=Path, default=DEFAULT_DBT_DIR)
    parser.add_argument(
        "--target", type=Path, help="dbt target folder (default: <dbt-dir>/target)"
    )
    parser.add_argument("--warehouse", type=Path, default=DEFAULT_WAREHOUSE)
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    target = args.target or args.dbt_dir / "target"
    if not (target / "semantic_manifest.json").exists():
        log.error(
            "%s has no semantic_manifest.json: run `uv run dbt parse` in dbt/ first",
            target,
        )
        return 1
    errors = check(
        args.dbt_dir,
        target,
        args.warehouse.resolve(),
        args.doc.read_text(encoding="utf-8"),
    )
    for error in errors[:50]:
        log.error(error)
    if errors:
        log.error("%d differences", len(errors))
        return 1
    log.info("Every MetricFlow KPI metric matches its mart column")
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
