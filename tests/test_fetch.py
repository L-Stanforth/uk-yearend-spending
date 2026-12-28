import zipfile
from dataclasses import replace
from pathlib import Path

import httpx
import pytest

from uk_yearend_spending.ingest.fetch import fetch

FIXTURE = (
    Path(__file__).parent / "fixtures/oscar1/2021_OSCAR_Extract_2019_20_trimmed.zip"
)
URL = "https://example.test/media/abc/2021_OSCAR_Extract_2019_20.zip"
INYEAR_FIXTURE = (
    Path(__file__).parent
    / "fixtures/oscar2/Transparency_MFO_In_Year_data_2021-22_trimmed.zip"
)
INYEAR_URL = "https://example.test/media/def/Transparency_MFO_In_Year_data_2021-22.zip"
FIXTURES = Path(__file__).parent / "fixtures"


@pytest.fixture(autouse=True)
def no_pause(monkeypatch: pytest.MonkeyPatch) -> None:
    monkeypatch.setattr("uk_yearend_spending.ingest.fetch.PAUSE_SECONDS", 0)


def test_fetch_downloads_into_a_folder_per_release_and_loads_once(
    tmp_path: Path,
) -> None:
    body = FIXTURE.read_bytes()
    sources = tmp_path / "oscar1.csv"
    sources.write_text(
        f"url,release,fy,bytes,sha256\n{URL},2021-11,2019-20,{len(body)},\n"
    )
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        return httpx.Response(200, content=body)

    client = httpx.Client(transport=httpx.MockTransport(handler))
    landing, bronze = tmp_path / "landing", tmp_path / "bronze"

    (first,) = fetch(sources, landing, bronze, client)
    (second,) = fetch(sources, landing, bronze, client)

    landed = landing / "oscar1_2019-20_2021-11" / "2021_OSCAR_Extract_2019_20.zip"
    assert landed.read_bytes() == body
    assert len(requests) == 1
    assert first.rows_loaded > 0 and not first.skipped
    assert second == replace(first, skipped=True)
    assert (bronze / "source_file" / f"{first.file_id}.parquet").exists()


def test_fetch_takes_the_loader_and_landing_folder_from_the_list_name(
    tmp_path: Path,
) -> None:
    body = INYEAR_FIXTURE.read_bytes()
    sources = tmp_path / "oscar2_inyear.csv"
    sources.write_text(
        f"url,release,fy,bytes,sha256\n{INYEAR_URL},2022-11,2021-22,{len(body)},\n"
    )
    client = httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=body))
    )
    landing, bronze = tmp_path / "landing", tmp_path / "bronze"

    results = fetch(sources, landing, bronze, client)

    landed = landing / "oscar2_inyear_2021-22_2022-11" / INYEAR_URL.rsplit("/", 1)[1]
    assert landed.read_bytes() == body
    with zipfile.ZipFile(INYEAR_FIXTURE) as zf:
        assert len(results) == len(zf.infolist())
    for result in results:
        assert (bronze / "oscar2_inyear_raw" / f"{result.file_id}.parquet").exists()


@pytest.mark.parametrize(
    ("era", "fixture"),
    [
        ("oscar2_annual", "oscar2/OSCAR_Annual_Data_2025-26_trimmed.xlsx"),
        ("reference_pesa", "reference/PSS_Nov_2026_Budgets_trimmed.xlsx"),
    ],
)
def test_fetch_loads_annual_and_reference_workbooks_by_list_name(
    tmp_path: Path, era: str, fixture: str
) -> None:
    body = (FIXTURES / fixture).read_bytes()
    url = f"https://example.test/media/ghi/{era}.xlsx"
    sources = tmp_path / f"{era}.csv"
    sources.write_text(
        f"url,release,fy,bytes,sha256\n{url},2026-11,2025-26,{len(body)},\n"
    )
    client = httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=body))
    )

    (result,) = fetch(sources, tmp_path / "landing", tmp_path / "bronze", client)

    assert result.rows_loaded > 0 and result.rows_rejected == 0
    assert (tmp_path / "bronze" / f"{era}_raw" / f"{result.file_id}.parquet").exists()


def test_fetch_downloads_annual_reports_into_a_folder_per_department_and_loads_nothing(
    tmp_path: Path,
) -> None:
    body = b"%PDF-1.7 not a real report"
    url = "https://example.test/media/jkl/annual-report.pdf"
    sources = tmp_path / "annual_reports.csv"
    sources.write_text(
        f"group_code,fy,url,bytes,sha256\nDFT004,2023-24,{url},{len(body)},\n"
    )
    client = httpx.Client(
        transport=httpx.MockTransport(lambda _: httpx.Response(200, content=body))
    )

    results = fetch(sources, tmp_path / "landing", tmp_path / "bronze", client)

    landed = (
        tmp_path / "landing" / "annual_reports_2023-24_DFT004" / "annual-report.pdf"
    )
    assert landed.read_bytes() == body
    assert results == []
    assert not (tmp_path / "bronze").exists()
