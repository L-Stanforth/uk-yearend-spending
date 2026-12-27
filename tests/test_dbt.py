import json
from decimal import ROUND_HALF_UP, Decimal
from pathlib import Path

import duckdb
from dbt.cli.main import dbtRunner

from uk_yearend_spending.ingest.oscar1 import load_oscar1_zip
from uk_yearend_spending.ingest.oscar2 import load_annual, load_inyear
from uk_yearend_spending.ingest.reference import load_reference_pesa

DBT_DIR = Path(__file__).parents[1] / "dbt"
FIXTURES = Path(__file__).parent / "fixtures/oscar1"
INYEAR_FIXTURE = (
    Path(__file__).parent
    / "fixtures/oscar2/Transparency_MFO_In_Year_data_2021-22_trimmed.zip"
)
ANNUAL_FIXTURE = (
    Path(__file__).parent / "fixtures/oscar2/OSCAR_Annual_Data_2025-26_trimmed.xlsx"
)
PSS_FIXTURE = (
    Path(__file__).parent / "fixtures/reference/PSS_Nov_2026_Budgets_trimmed.xlsx"
)
FISCAL_MONTHS = {
    "Period 0 - 19-20": 0,
    "Apr-19": 1,
    "May-19": 2,
    "Jun-19": 3,
    "Jul-19": 4,
    "Aug-19": 5,
    "Sep-19": 6,
    "Oct-19": 7,
    "Nov-19": 8,
    "Dec-19": 9,
    "Jan-20": 10,
    "Feb-20": 11,
    "Mar-20": 12,
}
# Control budget level that says DEL, AME or non-budget: L0 in OSCAR I, L1 in the in-year files
BUDGET_TYPES = {
    "DEPARTMENTAL EXPENDITURE LIMITS": "DEL",
    "ANNUALLY MANAGED EXPENDITURE": "AME",
    "DEL": "DEL",
    "AME": "AME",
    "NON-BUDGET": "NON-BUDGET",
}


def control_budget(budget_label: str, economic_budget: str) -> str:
    budget = BUDGET_TYPES[budget_label]
    if budget != "DEL":
        return budget
    return "CDEL" if economic_budget == "CAPITAL" else "RDEL"


def test_dbt_build_passes_on_the_fixture(tmp_path: Path, monkeypatch) -> None:
    bronze = tmp_path / "bronze"
    loaded = load_oscar1_zip(
        FIXTURES / "2022_OSCAR_Extract_2019_20_trimmed.zip",
        bronze,
        "https://example.test/2022.zip",
    )
    # The year's earlier release is in bronze too but not selected, so none of it may
    # reach staging. It has groups the 2022 release dropped, which have no seed rows.
    load_oscar1_zip(
        FIXTURES / "2021_OSCAR_Extract_2019_20_trimmed.zip",
        bronze,
        "https://example.test/2021.zip",
    )
    # 2021-22 is in both eras: OSCAR I has Plans and R13, the in-year file R1 to R13
    loaded_2021_22 = load_oscar1_zip(
        FIXTURES / "2022_OSCAR_Extract_2021_22_trimmed.zip",
        bronze,
        "https://example.test/2022_2021_22.zip",
    )
    loaded_inyear = load_inyear(
        INYEAR_FIXTURE, bronze, "https://example.test/inyear_2021_22.zip"
    )
    sources = tmp_path / "oscar1.csv"
    sources.write_text(
        "url,release,fy,bytes,sha256,is_selected\n"
        "https://example.test/2021.zip,2021-11,2019-20,0,,false\n"
        "https://example.test/2022.zip,2022-11,2019-20,0,,true\n"
        "https://example.test/2022_2021_22.zip,2022-11,2021-22,0,,true\n"
    )
    inyear_sources = tmp_path / "oscar2_inyear.csv"
    inyear_sources.write_text(
        "url,release,fy,bytes,sha256,is_selected\n"
        "https://example.test/inyear_2021_22.zip,2022-11,2021-22,0,,true\n"
    )
    (loaded_annual,) = load_annual(
        ANNUAL_FIXTURE, bronze, "https://example.test/annual_2025_26.xlsx"
    )
    load_reference_pesa(PSS_FIXTURE, bronze, "https://example.test/pss.xlsx")
    annual_sources = tmp_path / "oscar2_annual.csv"
    annual_sources.write_text(
        "url,release,fy,bytes,sha256,is_selected\n"
        "https://example.test/annual_2025_26.xlsx,2026-11,2025-26,0,,true\n"
    )
    reference_sources = tmp_path / "reference_pesa.csv"
    reference_sources.write_text(
        "url,release,fy,bytes,sha256,is_selected\n"
        "https://example.test/pss.xlsx,2026-11,2025-26,0,,true\n"
    )
    warehouse = tmp_path / "warehouse.duckdb"
    monkeypatch.setenv("DBT_DUCKDB_PATH", str(warehouse))

    result = dbtRunner().invoke(
        [
            "build",
            "--project-dir", str(DBT_DIR),
            "--profiles-dir", str(DBT_DIR),
            "--target-path", str(tmp_path / "target"),
            "--log-path", str(tmp_path / "logs"),
            "--vars", json.dumps(
                {
                    "bronze_dir": str(bronze),
                    "oscar1_sources": str(sources),
                    "oscar2_inyear_sources": str(inyear_sources),
                    "oscar2_annual_sources": str(annual_sources),
                    "reference_pesa_sources": str(reference_sources),
                }
            ),
        ]
    )  # fmt: skip

    assert result.success
    with duckdb.connect(str(warehouse)) as con:
        rows = con.execute(
            """SELECT raw.AMOUNT, raw.VERSION_CODE, raw.MONTH_SHORT_NAME,
                raw.CONTROL_BUDGET_L0_LONG_NAME, raw.ECONOMIC_BUDGET_CODE,
                stg.amount_gbp, stg.return_no, stg.fiscal_month, stg.control_budget
            FROM stg_oscar AS stg
            JOIN read_parquet(?) AS raw USING (file_id, row_number)
            WHERE file_id = ?""",
            [str(bronze / "oscar1_raw" / "*.parquet"), loaded.file_id],
        ).fetchall()
        inyear_rows = con.execute(
            """SELECT raw.AMOUNT, raw.return_code, raw.MONTH_SHORT_NAME, raw.STATUS_CODE,
                raw.CONTROL_BUDGET_L1_LONG_NAME, raw.ECONOMIC_BUDGET_CODE,
                stg.fy, stg.amount_gbp, stg.version_code, stg.return_no,
                stg.fiscal_month, stg.status_code, stg.control_budget
            FROM stg_oscar AS stg
            JOIN read_parquet(?) AS raw USING (file_id, row_number)""",
            [str(bronze / "oscar2_inyear_raw" / "*.parquet")],
        ).fetchall()
        (staged_2021_22_oscar1,) = con.execute(
            "SELECT COUNT(*) FROM stg_oscar WHERE file_id = ?",
            [loaded_2021_22.file_id],
        ).fetchone()
        # RDEL March straight from the raw R13 rows. Both departments have a non-zero
        # Period 0, so this fails if it's ever folded into March.
        march = con.execute(
            """WITH raw_march AS (
                SELECT stg.group_code, SUM(stg.amount_gbp) AS amount_gbp
                FROM stg_oscar AS stg
                JOIN account_flags AS flags USING (account_code)
                WHERE stg.version_code = 'R13' AND stg.month_name = 'Mar-20'
                    AND stg.control_budget_l0 = 'DEPARTMENTAL EXPENDITURE LIMITS'
                    AND stg.economic_budget_code <> 'CAPITAL'
                    AND NOT flags.is_non_cash
                    AND NOT flags.is_provision_utilisation
                GROUP BY stg.group_code
            )
            SELECT mart.group_code, mart.mar_gbp, raw_march.amount_gbp,
                mart.period_0_gbp, mart.run_rate_gbp
            FROM mart_phasing AS mart
            JOIN raw_march USING (group_code)
            WHERE mart.fy = '2019-20'
                AND mart.control_budget = 'RDEL' AND mart.cost_type = 'all'"""
        ).fetchall()
        eras = dict(
            con.execute(
                """SELECT version_code, list(DISTINCT source_era ORDER BY source_era)
                FROM int_oscar_status_resolved WHERE fy = '2021-22'
                GROUP BY version_code"""
            ).fetchall()
        )
        returns = {
            (group, return_no): flags
            for group, return_no, *flags in con.execute(
                """SELECT group_code, return_no, is_missing, is_all_locked, is_null_return
                FROM int_oscar_return_dept WHERE fy = '2021-22'"""
            ).fetchall()
        }
        phasing_2021_22 = {
            group: values
            for group, *values in con.execute(
                """SELECT group_code, mar_gbp, mar_first_reported_gbp,
                    march_index_first_reported
                FROM mart_phasing
                WHERE fy = '2021-22' AND control_budget = 'RDEL' AND cost_type = 'all'"""
            ).fetchall()
        }
        cross_check = con.execute(
            """SELECT group_code, control_budget, fiscal_month, amount_oscar1_gbp,
                amount_inyear_gbp, is_within_tolerance
            FROM int_oscar_era_cross_check"""
        ).fetchall()
        (staged_annual,) = con.execute(
            "SELECT COUNT(*) FROM stg_oscar_annual"
        ).fetchone()
        annual_groups = con.execute(
            """SELECT DISTINCT group_code, pesa_group_code, control_budget
            FROM int_oscar_annual_outturn"""
        ).fetchall()
        reconciliation = con.execute(
            """SELECT fy, control_budget, oscar_gbp, pesa_gbp, is_within_tolerance
            FROM mart_reconciliation
            WHERE department = 'MHCLG - Local Government' AND is_headline"""
        ).fetchall()
        (compared_years,) = con.execute(
            "SELECT list(DISTINCT fy) FROM mart_reconciliation"
        ).fetchone()
        rejects = con.execute(
            """SELECT source_era, rows_read, rows_rejected, rows_unexplained
            FROM mart_parse_rejects WHERE file_id = ?""",
            [loaded_annual.file_id],
        ).fetchall()
    assert len(rows) == loaded.rows_loaded
    for amount, version, month, budget, economic, *staged in rows:
        amount_gbp, return_no, fiscal_month, staged_budget = staged
        assert amount_gbp == int(amount.strip(" .")) * 1000
        assert return_no == (None if version == "PLANS" else int(version[1:]))
        assert fiscal_month == FISCAL_MONTHS[month]
        assert staged_budget == control_budget(budget, economic)
    assert staged_2021_22_oscar1 == loaded_2021_22.rows_loaded
    assert len(inyear_rows) == sum(r.rows_loaded for r in loaded_inyear)
    for amount, code, month, status, budget, economic, *staged in inyear_rows:
        fy, amount_gbp, version, return_no, fiscal_month, *rest = staged
        staged_status, staged_budget = rest
        assert fy == "2021-22"
        # £ thousands as decimal text, rounded to the penny as DuckDB rounds
        pounds = Decimal(amount) * 1000
        assert amount_gbp == pounds.quantize(Decimal("0.01"), ROUND_HALF_UP)
        assert (version, return_no) == (f"R{int(code[1:])}", int(code[1:]))
        assert month == f"P{fiscal_month:02d}"
        assert staged_status == status.upper()
        assert staged_budget == control_budget(budget, economic)
    assert {group for group, *_ in march} == {"HOF034", "DFT004"}
    for _, mar_gbp, raw_march_gbp, period_0_gbp, run_rate_gbp in march:
        assert mar_gbp == raw_march_gbp
        assert period_0_gbp != 0
        # The trimmed extract lacks some months, so the run rate is null, not built from zeros
        assert run_rate_gbp is None

    # OSCAR I wins the returns it holds; the in-year file supplies the rest
    assert eras == {
        "PLANS": ["oscar1"],
        "R13": ["oscar1"],
        "R1": ["oscar2_inyear"],
        "R3": ["oscar2_inyear"],
        "R11": ["oscar2_inyear"],
        "R12": ["oscar2_inyear"],
    }

    # Null rule: (is_missing, is_all_locked, is_null_return)
    assert returns["HMT087", 1] == [True, False, True]
    assert returns["HMT087", 3] == [False, True, True]
    assert returns["WOF091", 1] == [True, False, True]
    assert returns["WOF091", 12] == [False, True, True]
    assert returns["WOF091", 13] == [False, False, False]
    assert returns["DFT004", 12] == [False, False, False]
    # WOF091's R12 is entirely Locked, so its first-reported March is null, not zero,
    # while its final March comes from OSCAR I's R13
    wof_march, wof_first_march, wof_first_index = phasing_2021_22["WOF091"]
    assert wof_march is not None
    assert wof_first_march is None and wof_first_index is None
    assert phasing_2021_22["DFT004"][1] is not None

    # Cross-check: the fixture keeps WOF091's whole R13 in both eras, Period 0 aside
    assert {group for group, *_ in cross_check} == {"WOF091"}
    assert {month for _, budget, month, *_ in cross_check if budget == "RDEL"} == set(
        range(1, 13)
    )
    for _, _, _, oscar1_gbp, inyear_gbp, within in cross_check:
        assert oscar1_gbp == inyear_gbp and within

    # K24: MHCLG is one OSCAR group split across two PESA labels by its rows' PESA group,
    # and the Home Office's DEL income rows coded n/a stay out of both control totals
    assert staged_annual == loaded_annual.rows_loaded
    assert annual_groups == [("CLG085", "PESA_LGV", "RDEL")]
    assert reconciliation == [
        ("2025-26", "RDEL", Decimal("13812522000.00"), Decimal("13813000000.00"), True)
    ]
    assert compared_years == ["2025-26"]
    assert rejects == [("oscar2_annual", loaded_annual.rows_read, 0, 0)]
