import json
from pathlib import Path

import duckdb
import httpx
import pytest

from uk_yearend_spending.ingest import organisations, spend25k
from uk_yearend_spending.ingest.organisations import (
    API_URL,
    fetch_organisations,
    load_organisations,
    write_snapshot,
)


def org(slug: str, title: str, status: str = "live", superseded_by: str = "") -> dict:
    return {
        "title": title,
        "format": "Executive agency",
        "parent_organisations": [{"id": f"{API_URL}/department-for-education"}],
        "superseding_organisations": (
            [{"id": f"{API_URL}/{superseded_by}"}] if superseded_by else []
        ),
        "details": {
            "slug": slug,
            "abbreviation": slug[:3].upper(),
            "govuk_status": status,
            "closed_at": "2017-04-01T00:00:00+01:00" if status == "closed" else None,
        },
    }


PAGES = {
    1: [org("education-funding-agency", "Education Funding Agency", "closed",
            "education-and-skills-funding-agency")],
    2: [org("education-and-skills-funding-agency", "Education and Skills Funding Agency")],
}  # fmt: skip


def client() -> httpx.Client:
    def handler(request: httpx.Request) -> httpx.Response:
        page = int(request.url.params["page"])
        return httpx.Response(200, json={"pages": 2, "results": PAGES[page]})

    return httpx.Client(transport=httpx.MockTransport(handler))


def test_snapshot_pages_through_and_loads_one_row_per_organisation(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(spend25k, "PAUSE_SECONDS", 0)
    path = write_snapshot(fetch_organisations(client()), tmp_path / "orgs.json")
    (result,) = load_organisations(path, tmp_path / "bronze")
    rows = duckdb.execute(
        "SELECT slug, title, govuk_status, closed_at, parent_organisations,"
        " superseding_organisations FROM read_parquet(?) ORDER BY row_number",
        [str(tmp_path / "bronze/reference_govuk_org_raw/*.parquet")],
    ).fetchall()

    assert result.rows_loaded == 2
    # Sorted by slug, so the same list gives the same bytes and is loaded once
    assert rows == [
        ("education-and-skills-funding-agency", "Education and Skills Funding Agency",
         "live", "", "department-for-education", ""),
        ("education-funding-agency", "Education Funding Agency", "closed",
         "2017-04-01T00:00:00+01:00", "department-for-education",
         "education-and-skills-funding-agency"),
    ]  # fmt: skip
    assert json.loads(path.read_text())[0]["slug"] == rows[0][0]


def test_a_new_snapshot_replaces_the_last(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(spend25k, "PAUSE_SECONDS", 0)
    first = write_snapshot(fetch_organisations(client()), tmp_path / "a.json")
    load_organisations(first, tmp_path / "bronze")
    PAGES[2].append(org("ofqual", "Ofqual"))
    try:
        second = write_snapshot(fetch_organisations(client()), tmp_path / "b.json")
    finally:
        PAGES[2].pop()
    load_organisations(second, tmp_path / "bronze")

    count = duckdb.execute(
        "SELECT count(*) FROM read_parquet(?)",
        [str(tmp_path / "bronze/reference_govuk_org_raw/*.parquet")],
    ).fetchone()
    assert count == (3,)
    assert organisations.SOURCE_ERA == "reference_govuk_org"
