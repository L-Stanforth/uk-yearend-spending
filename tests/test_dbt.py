from decimal import ROUND_HALF_UP, Decimal

import duckdb
import pytest
from conftest import FixtureWarehouse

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


def test_dbt_build_passes_on_the_fixture(fixture_warehouse: FixtureWarehouse) -> None:
    bronze = fixture_warehouse.bronze
    warehouse = fixture_warehouse.warehouse
    loaded = fixture_warehouse.loaded
    loaded_2021_22 = fixture_warehouse.loaded_2021_22
    loaded_inyear = fixture_warehouse.loaded_inyear
    loaded_annual = fixture_warehouse.loaded_annual

    assert fixture_warehouse.dbt_success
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


def test_recipient_sectors_on_the_fixture(fixture_warehouse: FixtureWarehouse) -> None:
    with duckdb.connect(str(fixture_warehouse.warehouse)) as con:
        references = con.execute(
            "SELECT reference_norm, CAST(valid_from AS VARCHAR), recipient_sector, sector_source"
            " FROM int_sector_reference ORDER BY reference_norm, valid_from"
        ).fetchall()
        lines = con.execute(
            "SELECT DISTINCT supplier_norm, recipient_sector, sector_source"
            " FROM int_spend_line_sector ORDER BY supplier_norm"
        ).fetchall()
        private_lines = con.execute(
            "SELECT fiscal_month, amount_gbp, category FROM int_private_spend_line"
            " WHERE fiscal_month = 12 ORDER BY amount_gbp"
        ).fetchall()
        (public_lines,) = con.execute(
            "SELECT COUNT(*) FROM mart_transfers WHERE is_public_sector"
        ).fetchone()
        (k25,) = con.execute(
            "SELECT k25_classified_share FROM mart_data_quality"
            " WHERE group_code = 'DFT004' AND fy = '2019-20'"
        ).fetchone()

    # The real guide's rows: the Education Funding Agency closed and keeps its sector, RBS left
    # the public sector on 1 June 2024, the guide marks Public Health England private on closing
    # so GOV.UK's sector wins, and NHS Blood and Transplant (a public corporation) is NHS
    assert references == [
        ("DEPARTMENT FOR TRANSPORT", "1900-01-01", "central government", "ons guide"),
        ("DFT", "1900-01-01", "central government", "govuk abbreviation"),
        ("EDUCATION FUNDING AGENCY", "1900-01-01", "central government", "ons guide"),
        ("EFA", "1900-01-01", "central government", "govuk abbreviation"),
        (
            "KENT COUNTY COUNCIL",
            "1900-01-01",
            "local government and schools",
            "ons guide",
        ),
        ("NHS BLOOD AND TRANSPLANT", "1900-01-01", "NHS", "ons guide"),
        ("PHE", "1900-01-01", "central government", "govuk abbreviation"),
        (
            "PUBLIC HEALTH ENGLAND",
            "1900-01-01",
            "central government",
            "govuk organisations",
        ),
        ("ROYAL BANK OF SCOTLAND", "1900-01-01", "other public sector", "ons guide"),
        (
            "ROYAL BANK OF SCOTLAND",
            "2024-06-01",
            "private and third sector",
            "ons guide",
        ),
    ]
    # The synthetic files' two companies are private; the arm's-length body is in neither list
    assert lines == [
        ("EXAMPLE ARMS LENGTH BODY", "unclassified", "unmatched"),
        ("EXAMPLE CONSULTING", "private and third sector", "company name"),
        ("EXAMPLE IT", "private and third sector", "company name"),
    ]
    # What's bought leaves out the arm's-length body's £1.2m, which isn't a payment to the public
    # sector either
    assert private_lines == [
        (12, Decimal("-25500.50"), "IT and digital"),
        (12, Decimal("30000.00"), "professional services"),
    ]
    assert public_lines == 0
    # March's two company lines (the credit counted either way) plus the April to February
    # file, all of it to the two companies: £495,000, £770,000 and one £1.5m payment
    april_to_february = 495000 + 770000 + 1500000
    assert k25 == pytest.approx(
        (30000 + 25500.5 + april_to_february)
        / (30000 + 1200000 + 25500.5 + april_to_february)
    )
