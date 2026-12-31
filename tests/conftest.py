import json
from dataclasses import dataclass
from pathlib import Path

import pytest
from dbt.adapters.duckdb.connections import DuckDBConnectionManager
from dbt.cli.main import dbtRunner

from uk_yearend_spending.ingest.organisations import load_organisations
from uk_yearend_spending.ingest.oscar1 import LoadResult, load_oscar1_zip
from uk_yearend_spending.ingest.oscar2 import load_annual, load_inyear
from uk_yearend_spending.ingest.reference import (
    load_reference_pesa,
    load_reference_pscg,
)
from uk_yearend_spending.ingest.spend25k_load import load_spend25k

DBT_DIR = Path(__file__).parents[1] / "dbt"
FIXTURES = Path(__file__).parent / "fixtures"


@dataclass(frozen=True)
class FixtureWarehouse:
    """Bronze loaded from the trimmed fixtures and the warehouse dbt built from it."""

    bronze: Path
    warehouse: Path
    target: Path
    dbt_success: bool
    loaded: LoadResult
    loaded_2021_22: LoadResult
    loaded_inyear: list[LoadResult]
    loaded_annual: LoadResult


@pytest.fixture(scope="session")
def fixture_warehouse(tmp_path_factory: pytest.TempPathFactory) -> FixtureWarehouse:
    """Load every fixture into a temporary bronze and run dbt build over it, once."""
    tmp_path = tmp_path_factory.mktemp("fixture_warehouse")
    bronze = tmp_path / "bronze"
    loaded = load_oscar1_zip(
        FIXTURES / "oscar1/2022_OSCAR_Extract_2019_20_trimmed.zip",
        bronze,
        "https://example.test/2022.zip",
    )
    # The year's earlier release is in bronze too but not selected, so none of it may
    # reach staging. It has groups the 2022 release dropped, which have no seed rows.
    load_oscar1_zip(
        FIXTURES / "oscar1/2021_OSCAR_Extract_2019_20_trimmed.zip",
        bronze,
        "https://example.test/2021.zip",
    )
    # 2021-22 is in both eras: OSCAR I has Plans and R13, the in-year file R1 to R13
    loaded_2021_22 = load_oscar1_zip(
        FIXTURES / "oscar1/2022_OSCAR_Extract_2021_22_trimmed.zip",
        bronze,
        "https://example.test/2022_2021_22.zip",
    )
    loaded_inyear = load_inyear(
        FIXTURES / "oscar2/Transparency_MFO_In_Year_data_2021-22_trimmed.zip",
        bronze,
        "https://example.test/inyear_2021_22.zip",
    )
    (loaded_annual,) = load_annual(
        FIXTURES / "oscar2/OSCAR_Annual_Data_2025-26_trimmed.xlsx",
        bronze,
        "https://example.test/annual_2025_26.xlsx",
    )
    load_reference_pesa(
        FIXTURES / "reference/PSS_Nov_2026_Budgets_trimmed.xlsx",
        bronze,
        "https://example.test/pss.xlsx",
    )
    load_reference_pscg(
        FIXTURES / "reference/pscgdec2026_trimmed.xlsx",
        bronze,
        "https://example.test/pscg.xlsx",
    )
    load_organisations(FIXTURES / "reference/govuk_organisations_trimmed.json", bronze)
    load_spend25k(
        FIXTURES / "spend25k/synthetic_spend_over_25000_march_2020.csv",
        bronze,
        "https://example.test/spend_march_2020.csv",
    )
    load_spend25k(
        FIXTURES
        / "spend25k/synthetic_spend_over_25000_april_2019_to_february_2020.csv",
        bronze,
        "https://example.test/spend_2019_20.csv",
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
    pscg_sources = tmp_path / "reference_pscg.csv"
    pscg_sources.write_text(
        "url,release,fy,bytes,sha256,is_selected\n"
        "https://example.test/pscg.xlsx,2026-12,2026-27,0,,true\n"
    )
    # The synthetic files are filed under DfT, so their blank entity maps through map_source_org.
    # Together they make DfT 2019-20 a complete year.
    spend25k_sources = tmp_path / "spend25k.csv"
    spend25k_sources.write_text(
        "group_code,fy,period_start,period_end,title,page,url,format,bytes,sha256\n"
        "DFT004,2019-20,2020-03,2020-03,Synthetic March 2020,/government/publications/example,"
        "https://example.test/spend_march_2020.csv,csv,0,\n"
        "DFT004,2019-20,2019-04,2020-02,Synthetic April 2019 to February 2020,"
        "/government/publications/example,https://example.test/spend_2019_20.csv,csv,0,\n"
    )
    warehouse = tmp_path / "warehouse.duckdb"

    with pytest.MonkeyPatch.context() as monkeypatch:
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
                        "spend25k_sources": str(spend25k_sources),
                        "reference_pscg_sources": str(pscg_sources),
                    }
                ),
            ]
        )  # fmt: skip
    # dbt keeps its DuckDB connection open after the run, holding the file lock
    DuckDBConnectionManager.close_all_connections()

    return FixtureWarehouse(
        bronze=bronze,
        warehouse=warehouse,
        target=tmp_path / "target",
        dbt_success=result.success,
        loaded=loaded,
        loaded_2021_22=loaded_2021_22,
        loaded_inyear=loaded_inyear,
        loaded_annual=loaded_annual,
    )
