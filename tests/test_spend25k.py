import csv
from pathlib import Path

import httpx
import pytest

from uk_yearend_spending.ingest import spend25k
from uk_yearend_spending.ingest.fetch import fetch
from uk_yearend_spending.ingest.spend25k import (
    discover,
    get_json,
    one_format_each,
    parse_period,
    spend_files,
    write_manifest,
)


@pytest.mark.parametrize(
    ("texts", "expected"),
    [
        (["DfT's spending over £25,000 for March 2020"], ((2020, 3), (2020, 3))),
        (["HMT_spending_over_25000_for_Mar_26.csv"], ((2026, 3), (2026, 3))),
        (["dft-monthly-spend-201304.csv"], ((2013, 4), (2013, 4))),
        (["Expenditure-Over-25000-APRIL-2024.xlsx-Sheet1.csv"], ((2024, 4), (2024, 4))),
        (["HO_FY1516_AP4_Proc_Spend_25K_ODS.ods"], ((2015, 7), (2015, 7))),
        (["HO_FY1617_AP12_Proc_Spend_25K.csv"], ((2017, 3), (2017, 3))),
        (
            ["Independent Office for Police Conduct: January to December 2021"],
            ((2021, 1), (2021, 12)),
        ),
        (
            ["Security Industry Authority: April to December 2022"],
            ((2022, 4), (2022, 12)),
        ),
        (
            ["MOJ spend control data: January 2025 to March 2025"],
            ((2025, 1), (2025, 3)),
        ),
        (
            ["DWP: spending over £25,000, November 2016 to March 2017"],
            ((2016, 11), (2017, 3)),
        ),
        (
            ["MOD's spending over £25,000 for November and December 2016"],
            ((2016, 11), (2016, 12)),
        ),
        (["GLAA Spending Over £25,000: 2018"], ((2018, 1), (2018, 12))),
        (
            ["DfE and executive agency spend over £25,000: 2018 to 2019"],
            ((2018, 4), (2019, 3)),
        ),
        # A misspelt month falls through to the page title, not to the title's year
        (
            [
                "DHSC: spending over £25,000, Sebtember 2020",
                "x.csv",
                "DHSC: spending, September 2020",
            ],
            ((2020, 9), (2020, 9)),
        ),
        (["Glossary of terms"], None),
    ],
)
def test_parse_period_reads_the_titles_departments_use(texts, expected) -> None:
    assert parse_period(*texts) == expected


def attachment(title: str, filename: str, size: int = 100) -> dict:
    return {
        "title": title,
        "filename": filename,
        "url": f"https://assets.example.test/media/{filename}",
        "file_size": size,
    }


def page(base_path: str, title: str, *attachments: dict) -> dict:
    return {
        "base_path": base_path,
        "title": title,
        "details": {"attachments": list(attachments)},
    }


def test_spend_files_keeps_25k_files_in_the_project_months() -> None:
    files = spend_files(
        "MOD017",
        page(
            "/government/publications/mod-spending-2016",
            "MOD: spending over £25,000, January to December 2016",
            attachment("MOD's spending over £25,000 for March 2016", "mar16.csv"),
            attachment("MOD's spending over £25,000 for April 2016", "apr16.csv"),
            attachment(
                "MOD's government procurement card spending over £500 for April 2016",
                "gpc.csv",
            ),
            attachment("Exemptions (PDF)", "exemptions.pdf"),
        ),
    )
    assert [(f.period_start, f.fy, f.format) for f in files] == [
        ("2016-04", "2016-17", "csv")
    ]


def test_spend_files_keeps_over_500_files_only_on_25k_pages() -> None:
    dft = page(
        "/government/publications/dft-spending-over-25000-march-2017",
        "DfT: spending over £25,000, March 2017",
        attachment("DfT's spending over £500 for March 2017", "mar17.csv"),
    )
    dfe = page(
        "/government/publications/dfe-epcs-spend-over-500-2024-to-2025",
        "DfE spend over £500 by ePCS: 2024 to 2025",
        attachment("DfE spend over £500 by ePCS: April 2024", "apr24.csv"),
    )
    assert [f.period_start for f in spend_files("DFT004", dft)] == ["2017-03"]
    assert list(spend_files("DFE022", dfe)) == []


def test_spend_files_keeps_the_april_after_the_last_year_and_no_later() -> None:
    files = spend_files(
        "DWP032",
        page(
            "/p",
            "DWP spending over £25,000",
            attachment("DWP spending over £25,000, April 2026", "apr26.csv"),
            attachment("DWP spending over £25,000, May 2026", "may26.csv"),
        ),
    )
    assert [f.period_start for f in files] == ["2026-04"]


def test_get_json_retries_a_dropped_connection_and_a_server_error(
    monkeypatch: pytest.MonkeyPatch,
) -> None:
    monkeypatch.setattr(spend25k.time, "sleep", lambda seconds: None)
    replies = iter(["reset", 503, 200])

    def handler(request: httpx.Request) -> httpx.Response:
        reply = next(replies)
        if reply == "reset":
            raise httpx.ReadError("Connection reset by peer", request=request)
        return httpx.Response(reply, json={"ok": reply == 200})

    client = httpx.Client(transport=httpx.MockTransport(handler))
    assert get_json(client, "https://www.gov.uk/api/x") == {"ok": True}

    replies = iter(["reset"] * 3)
    with pytest.raises(httpx.ReadError):
        get_json(client, "https://www.gov.uk/api/x")


def test_one_format_each_keeps_csv_and_every_file_of_that_format() -> None:
    files = list(
        spend_files(
            "HOF034",
            page(
                "/ho-2019",
                "Home Office spending over £25,000: 2019",
                attachment("Home Office spending over £25,000: May 2019", "may19.ods"),
                attachment(
                    "Home Office spending over £25,000: May 2019 (CSV)", "may19.csv"
                ),
                attachment(
                    "Judicial Appointments Commission spend: May 2019", "jac.csv"
                ),
                attachment(
                    "Judicial Appointments Commission spend: May 2019", "lsb.csv"
                ),
            ),
        )
    )
    assert [f.url.rsplit("/", 1)[1] for f in one_format_each(files)] == [
        "jac.csv",
        "lsb.csv",
        "may19.csv",
    ]


def gov_uk(
    pages: dict[str, dict], body: bytes
) -> tuple[httpx.Client, list[httpx.Request]]:
    """A client serving a search listing the pages, their content, and every file."""
    requests: list[httpx.Request] = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request)
        if request.url.path == "/api/search.json":
            results = [
                {"title": p["title"], "link": path, "format": "transparency"}
                for path, p in pages.items()
            ]
            results.append(
                {"title": "Spend over £25k manual", "link": "/m", "format": "manual"}
            )
            results.append(
                {
                    "title": "MoJ spending over £500 on a GPC: 2025",
                    "link": "/moj-spending-over-500-on-a-gpc-2025",
                    "format": "transparency",
                }
            )
            return httpx.Response(200, json={"results": results})
        if request.url.path.startswith("/api/content"):
            return httpx.Response(
                200, json=pages[request.url.path.removeprefix("/api/content")]
            )
        return httpx.Response(200, content=body)

    return httpx.Client(transport=httpx.MockTransport(handler)), requests


def test_discover_writes_a_manifest_that_fetch_downloads_once(
    tmp_path: Path, monkeypatch: pytest.MonkeyPatch
) -> None:
    monkeypatch.setattr(spend25k, "PAUSE_SECONDS", 0)
    monkeypatch.setattr("uk_yearend_spending.ingest.fetch.PAUSE_SECONDS", 0)
    body = b"Department family,Entity,Date,Amount\n"
    pages = {
        # DWP's 2016 page says "payments", not spending
        "/dft-march-2020": page(
            "/dft-march-2020",
            "DfT payments over £25,000 for 2020",
            attachment(
                "DfT's spending over £25,000 for March 2020", "mar20.csv", len(body)
            ),
        )
    }
    departments = tmp_path / "departments.csv"
    departments.write_text(
        "group_code,department,organisation\nDFT004,DfT,department-for-transport\n"
    )
    client, requests = gov_uk(pages, body)

    manifest = tmp_path / "spend25k.csv"
    write_manifest(discover(client, departments), manifest)
    with manifest.open(newline="") as f:
        (row,) = csv.DictReader(f)
    assert (row["group_code"], row["fy"], row["period_start"], row["bytes"]) == (
        "DFT004",
        "2019-20",
        "2020-03",
        str(len(body)),
    )
    # The manual and card spending pages from the search were never read
    read = {r.url.path for r in requests}
    assert "/api/content/m" not in read
    assert "/api/content/moj-spending-over-500-on-a-gpc-2025" not in read

    landing = tmp_path / "landing"
    fetch(manifest, landing, tmp_path / "bronze", client)
    downloads = len(requests)
    fetch(manifest, landing, tmp_path / "bronze", client)
    assert (landing / "spend25k_2019-20_DFT004" / "mar20.csv").read_bytes() == body
    assert len(requests) == downloads
