"""Check that the KPI IDs in dbt column meta match the catalogue in doc 03 (test T6).

Every ID tagged on a model column (`config: {meta: {kpi: ...}}`) must be in the
catalogue, and every catalogue ID must be tagged somewhere or listed in NOT_YET_BUILT.
Run `uv run dbt parse` in dbt/ first so the manifest is current.

    uv run python -m uk_yearend_spending.kpi_meta
"""

import argparse
import json
import logging
import re
from pathlib import Path

DEFAULT_DOC = Path("docs/design/03-kpi-definitions.md")
DEFAULT_MANIFEST = Path("dbt/target/manifest.json")
KPI_ID = re.compile(r"K\d{2}b?")
# Catalogue metrics no model column has yet (stages 2 and 3). The check fails while a
# built ID stays here, so remove each one as its column gets tagged.
NOT_YET_BUILT = frozenset(
    {
        "K07", "K08", "K09", "K10", "K11", "K12", "K13", "K14", "K15", "K16", "K17",
        "K18", "K19", "K20", "K21", "K22", "K23", "K25", "K26", "K28", "K29", "K30",
    }
)  # fmt: skip

log = logging.getLogger(__name__)


def parse_catalogue(markdown: str) -> set[str]:
    """Return the KPI IDs that head a row of a table whose first column is "ID"."""
    ids = set()
    in_id_table = False
    previous = ""
    for line in markdown.splitlines():
        if line.startswith("|"):
            first_cell = line.split("|")[1].strip()
            if not previous.startswith("|"):
                # Other tables also start rows with IDs, such as the years table's K35
                in_id_table = first_cell == "ID"
            elif in_id_table and KPI_ID.fullmatch(first_cell):
                ids.add(first_cell)
        previous = line
    return ids


def built_kpis(manifest: dict) -> dict[str, list[tuple[str, str]]]:
    """Map each KPI ID tagged on a model column to its (model, column) pairs."""
    built: dict[str, list[tuple[str, str]]] = {}
    for node in manifest["nodes"].values():
        if node["resource_type"] != "model":
            continue
        for column in node["columns"].values():
            ids = set()
            config_meta = column.get("config", {}).get("meta", {})
            # dbt 1.12 writes column meta to both places; read both so either is enough
            for meta in (column.get("meta", {}), config_meta):
                value = meta.get("kpi", [])
                ids.update(map(str, value if isinstance(value, list) else [value]))
            for kpi in ids:
                built.setdefault(kpi, []).append((node["name"], column["name"]))
    return built


def check(
    catalogue: set[str],
    built: dict[str, list[tuple[str, str]]],
    pending: frozenset[str],
) -> list[str]:
    """Return one error per mismatch between the catalogue, dbt meta and pending IDs."""
    errors = []
    for kpi in sorted(built.keys() - catalogue):
        places = ", ".join(f"{model}.{column}" for model, column in sorted(built[kpi]))
        errors.append(f"{kpi} is tagged on {places} but is not in the catalogue")
    for kpi in sorted(catalogue - built.keys() - pending):
        errors.append(f"{kpi} is in the catalogue but no model column has it in meta")
    for kpi in sorted(pending & built.keys()):
        errors.append(f"{kpi} is tagged in dbt meta, so remove it from NOT_YET_BUILT")
    for kpi in sorted(pending - catalogue):
        errors.append(f"{kpi} is in NOT_YET_BUILT but not in the catalogue")
    return errors


def main(argv: list[str] | None = None) -> int:
    """Command-line entry point: 0 when doc 03 and dbt meta agree, 1 otherwise."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--doc", type=Path, default=DEFAULT_DOC)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args(argv)
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    if not args.manifest.exists():
        log.error("%s not found: run `uv run dbt parse` in dbt/ first", args.manifest)
        return 1
    catalogue = parse_catalogue(args.doc.read_text(encoding="utf-8"))
    built = built_kpis(json.loads(args.manifest.read_text(encoding="utf-8")))
    errors = check(catalogue, built, NOT_YET_BUILT)
    for error in errors:
        log.error(error)
    if errors:
        return 1
    log.info(
        "KPI meta matches doc 03: %d of %d catalogue IDs tagged, %d not yet built",
        len(built),
        len(catalogue),
        len(NOT_YET_BUILT),
    )
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
