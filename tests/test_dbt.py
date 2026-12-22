import json
from pathlib import Path

import duckdb
from dbt.cli.main import dbtRunner

from uk_yearend_spending.ingest.oscar1 import load_oscar1_zip

DBT_DIR = Path(__file__).parents[1] / "dbt"
FIXTURES = Path(__file__).parent / "fixtures/oscar1"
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
    sources = tmp_path / "oscar1.csv"
    sources.write_text(
        "url,release,fy,bytes,sha256,is_selected\n"
        "https://example.test/2021.zip,2021-11,2019-20,0,,false\n"
        "https://example.test/2022.zip,2022-11,2019-20,0,,true\n"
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
                {"bronze_dir": str(bronze), "oscar1_sources": str(sources)}
            ),
        ]
    )  # fmt: skip

    assert result.success
    with duckdb.connect(str(warehouse)) as con:
        rows = con.execute(
            """SELECT raw.AMOUNT, raw.VERSION_CODE, raw.MONTH_SHORT_NAME,
                stg.amount_gbp, stg.return_no, stg.fiscal_month
            FROM stg_oscar AS stg
            JOIN read_parquet(?) AS raw USING (file_id, row_number)""",
            [str(bronze / "oscar1_raw" / "*.parquet")],
        ).fetchall()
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
            WHERE mart.control_budget = 'RDEL' AND mart.cost_type = 'all'"""
        ).fetchall()
    assert len(rows) == loaded.rows_loaded
    for amount, version, month, amount_gbp, return_no, fiscal_month in rows:
        assert amount_gbp == int(amount.strip(" .")) * 1000
        assert return_no == (None if version == "PLANS" else int(version[1:]))
        assert fiscal_month == FISCAL_MONTHS[month]
    assert {group for group, *_ in march} == {"HOF034", "DFT004"}
    for _, mar_gbp, raw_march_gbp, period_0_gbp, run_rate_gbp in march:
        assert mar_gbp == raw_march_gbp
        assert period_0_gbp != 0
        # The trimmed extract lacks some months, so the run rate is null, not built from zeros
        assert run_rate_gbp is None
