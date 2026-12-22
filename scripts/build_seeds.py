"""Write the dbt seeds release_calendar, account_flags and included_groups.

release_calendar follows HM Treasury's period-version workbook: return Rn holds actuals
for months 1 to n. account_flags and included_groups are read from the OSCAR bronze files
that the source list selects, one per year (ADR 0010), so rerun this after changing the
selection or loading a new year, and review the diff.

    uv run python scripts/build_seeds.py
"""

import argparse
import csv
import logging
from pathlib import Path

import duckdb

BRONZE_DIR = Path("data/bronze")
SOURCES = Path("sources/oscar1.csv")
SEEDS_DIR = Path("dbt/seeds")
FIRST_FY, LAST_FY = 2016, 2025

# Accounting entries with no purchasing behind them leave controllable spend (doc 03,
# ADR 0008): depreciation, impairments and provisions, plus disposals, write-offs and
# notional items. Economic groups as named in 2019-20.
NON_CASH_ECONOMIC_GROUPS = {
    "P1",  # depreciation/amortisation (ringfenced)
    "P4",  # depreciation/amortisation (non-ringfenced)
    "P2",  # impairment/revaluation (ringfenced)
    "P3",  # student loans impairment (ringfenced)
    "L1",  # take up and utilisation of provision
    "L2",  # unwinding of discount rate (provisions)
    "L4",  # take up and utilisation of pensions provision
    "L5",  # unwinding of discount rate (pensions)
    "M1",  # take up and utilisation of provisions (ECL model)
    "E3",  # take up and utilisation of provisions (general, capitalised)
    "X1",  # profit/loss on disposal of fixed assets
    "X2",  # profit/loss on disposal of intangible assets
    "X4",  # profit/loss on disposal of financial assets
    "R1",  # loan write-offs (mutual consent)
    "M2",  # ECL loan write-offs (mutual consent)
    "R2",  # bad debts
    "F2",  # inventory write-offs
    "Y1",  # notional items
}

# ADR 0006 section 5. Codes are departmental group codes without the .GROUP suffix.
PARLIAMENTARY = {
    "HOA038",
    "HOC036",
    "HOL037",
    "IPS069",
    "NAO050",
    "ELC011",
    "LGB071",
    "OPC060",
    # From 2020-21. Its Estimate is laid by the Parliamentary Works Estimates Commission, not HM Treasury
    "PRR079",
}
DEVOLVED = {"NIE099", "SCT075", "WAG090"}
NAMED_10 = {
    "DFT004",
    "HMR041",
    "DOH033",
    "HOF034",
    "DFE022",
    "CAB010",
    "MOJ047",
    "MOD017",
    "DWP032",
    "HMT087",
}

log = logging.getLogger(__name__)


def release_calendar() -> list[dict]:
    """One row per FY x return R0-R13. R12 is the first with March as an actual; R13 is final."""
    return [
        {
            "fy": f"{year}-{(year + 1) % 100:02d}",
            "return_no": n,
            "return_label": f"R{n}",
            "months_outturn": min(n, 12),
            "is_first_march_actual": n == 12,
            "is_final": n == 13,
            "is_r_se": None,
        }
        for year in range(FIRST_FY, LAST_FY + 1)
        for n in range(14)
    ]


def selected_raw_files(
    con: duckdb.DuckDBPyConnection, bronze_dir: Path, sources: Path
) -> list[str]:
    """Bronze Parquet paths of the files the source list selects."""
    rows = con.execute(
        """
        SELECT source_list.url, manifest.file_id
        FROM read_csv(?, header = true) AS source_list
        LEFT JOIN read_parquet(?) AS manifest
            ON manifest.source_url = source_list.url
        WHERE source_list.is_selected
        """,
        [str(sources), str(bronze_dir / "source_file" / "*.parquet")],
    ).fetchall()
    missing = [url for url, file_id in rows if file_id is None]
    if missing:
        raise ValueError(f"Selected files not loaded into bronze: {missing}")
    return [
        str(bronze_dir / "oscar1_raw" / f"{file_id}.parquet") for _, file_id in rows
    ]


def account_flags(con: duckdb.DuckDBPyConnection, raw: list[str]) -> list[dict]:
    """One row per chart of accounts level 5 code, with its pay, non-cash, utilisation and comparable flags."""
    rows = con.execute(
        """
        SELECT
            CHART_OF_ACCOUNTS_L5_CODE,
            MAX(CHART_OF_ACCOUNTS_L5_LONG_NAME),
            ECONOMIC_GROUP_CODE,
            ECONOMIC_CATEGORY_CODE,
            PESA_ECONOMIC_GROUP_CODE,
            ESA_GROUP_CODE
        FROM read_parquet(?)
        GROUP BY ALL
        ORDER BY ALL
        """,
        [raw],
    ).fetchall()
    codes = [row[0] for row in rows]
    if len(codes) != len(set(codes)):
        raise ValueError(
            "An account code has more than one classification across the selected years"
        )
    flags = []
    for code, name, group, category, pesa_group, esa_group in rows:
        is_pay = pesa_group == "STAFF COSTS"
        is_non_cash = group in NON_CASH_ECONOMIC_GROUPS
        # Paying out a provision set up in AME earlier scores in DEL, so it leaves controllable spend (ADR 0009)
        is_provision_utilisation = "UTILISATION OF PROVISIONS" in name.upper()
        flags.append(
            {
                "account_code": code,
                "account_name": name,
                "economic_group_code": group,
                "economic_category_code": category,
                "pesa_economic_group_code": pesa_group,
                "esa_group_code": esa_group,
                "is_pay": is_pay,
                "is_non_cash": is_non_cash,
                "is_provision_utilisation": is_provision_utilisation,
                "is_comparable_to_25k": not (
                    is_pay or is_non_cash or is_provision_utilisation
                ),
            }
        )
    return flags


def included_groups(con: duckdb.DuckDBPyConnection, raw: list[str]) -> list[dict]:
    """One row per FY x departmental group, with whether accruals questions 1-3 cover it."""
    rows = con.execute(
        r"""
        SELECT DISTINCT
            YEAR_SHORT_NAME,
            regexp_replace(DEPARTMENT_GROUP_CODE, '\.GROUP$', ''),
            DEPARTMENT_GROUP_LONG_NAME,
            NULLIF(BX_VALIDATION_GROUP_CODE, 'n/a'),
            -- Groups found only in Plans (e.g. DECC after its abolition) have no monthly figures
            BOOL_OR(
                VERSION_CODE <> 'PLANS'
                AND CONTROL_BUDGET_L0_LONG_NAME = 'DEPARTMENTAL EXPENDITURE LIMITS'
                AND ECONOMIC_BUDGET_CODE = 'RESOURCE'
            ) OVER (PARTITION BY YEAR_SHORT_NAME, DEPARTMENT_GROUP_CODE)
        FROM read_parquet(?)
        ORDER BY ALL
        """,
        [raw],
    ).fetchall()
    keys = [row[:2] for row in rows]
    if len(keys) != len(set(keys)):
        raise ValueError("A group has more than one name or BX group in a year")
    missing = (PARLIAMENTARY | DEVOLVED | NAMED_10) - {code for _, code in keys}
    if missing:
        raise ValueError(f"Listed group codes not in bronze: {sorted(missing)}")

    groups = []
    for fy, code, name, bx_group, has_inyear_rdel in rows:
        if code in DEVOLVED:
            reason = "devolved"
        elif code in PARLIAMENTARY:
            reason = "parliamentary"
        elif bx_group is None:
            reason = "no BX group"
        elif not has_inyear_rdel:
            reason = "no in-year RDEL returns"
        else:
            reason = None
        groups.append(
            {
                "fy": fy,
                "group_code": code,
                "group_name": name,
                "bx_validation_group": bx_group,
                "is_included": reason is None,
                "is_named_10": code in NAMED_10,
                "exclusion_reason": reason,
            }
        )
    for fy in sorted({g["fy"] for g in groups}):
        included = {
            g["group_code"] for g in groups if g["fy"] == fy and g["is_included"]
        }
        if NAMED_10 - included:
            raise ValueError(
                f"Named departments not included in {fy}: {sorted(NAMED_10 - included)}"
            )
    return groups


def write_csv(path: Path, rows: list[dict]) -> None:
    def cell(value: object) -> object:
        if isinstance(value, bool):
            return str(value).lower()
        return "" if value is None else value

    with path.open("w", encoding="utf-8", newline="") as f:
        writer = csv.DictWriter(f, fieldnames=list(rows[0]), lineterminator="\n")
        writer.writeheader()
        writer.writerows(
            {key: cell(value) for key, value in row.items()} for row in rows
        )
    log.info("Wrote %s: %d rows", path, len(rows))


def main() -> None:
    """Write the three seed CSVs."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--bronze-dir", type=Path, default=BRONZE_DIR)
    parser.add_argument("--sources", type=Path, default=SOURCES)
    parser.add_argument("--seeds-dir", type=Path, default=SEEDS_DIR)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    with duckdb.connect() as con:
        raw = selected_raw_files(con, args.bronze_dir, args.sources)
        write_csv(args.seeds_dir / "release_calendar.csv", release_calendar())
        write_csv(args.seeds_dir / "account_flags.csv", account_flags(con, raw))
        write_csv(args.seeds_dir / "included_groups.csv", included_groups(con, raw))


if __name__ == "__main__":
    main()
