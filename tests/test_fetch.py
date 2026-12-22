from dataclasses import replace
from pathlib import Path

import httpx

from uk_yearend_spending.ingest.fetch import fetch

FIXTURE = (
    Path(__file__).parent / "fixtures/oscar1/2021_OSCAR_Extract_2019_20_trimmed.zip"
)
URL = "https://example.test/media/abc/2021_OSCAR_Extract_2019_20.zip"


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
