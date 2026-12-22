import json
from pathlib import Path

import duckdb
from dbt.cli.main import dbtRunner

from uk_yearend_spending.ingest.oscar1 import load_oscar1_zip

DBT_DIR = Path(__file__).parents[1] / "dbt"
FIXTURE = (
    Path(__file__).parent / "fixtures/oscar1/2021_OSCAR_Extract_2019_20_trimmed.zip"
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


def test_dbt_build_passes_on_the_fixture(tmp_path: Path, monkeypatch) -> None:
    bronze = tmp_path / "bronze"
    loaded = load_oscar1_zip(FIXTURE, bronze, "https://example.test/fixture.zip")
    warehouse = tmp_path / "warehouse.duckdb"
    monkeypatch.setenv("DBT_DUCKDB_PATH", str(warehouse))

    result = dbtRunner().invoke(
        [
            "build",
            "--project-dir", str(DBT_DIR),
            "--profiles-dir", str(DBT_DIR),
            "--target-path", str(tmp_path / "target"),
            "--log-path", str(tmp_path / "logs"),
            "--vars", json.dumps({"bronze_dir": str(bronze)}),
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
    assert len(rows) == loaded.rows_loaded
    for amount, version, month, amount_gbp, return_no, fiscal_month in rows:
        assert amount_gbp == int(amount.strip(" .")) * 1000
        assert return_no == (None if version == "PLANS" else int(version[1:]))
        assert fiscal_month == FISCAL_MONTHS[month]
