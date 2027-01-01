"""Snapshot the GOV.UK organisations list into bronze as reference_govuk_org_raw.

The list (GOV.UK Organisations API, 64 pages of 20, closed bodies included) is one of
the K19 sector references: a £25k supplier named like a government organisation, or
like one that has closed or been renamed, is central government. The pages are saved
as one JSON file sorted by slug, so an unchanged list has the same bytes and isn't
loaded again; a changed one replaces the last snapshot.

    uv run python -m uk_yearend_spending.ingest.organisations
"""

import argparse
import datetime as dt
import json
import logging
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

import httpx

from uk_yearend_spending.ingest.fetch import DEFAULT_LANDING_DIR, USER_AGENT
from uk_yearend_spending.ingest.oscar1 import DEFAULT_BRONZE_DIR, LoadResult, Records
from uk_yearend_spending.ingest.oscar2 import load_workbook
from uk_yearend_spending.ingest.spend25k import get_json

API_URL = "https://www.gov.uk/api/organisations"
SOURCE_ERA = "reference_govuk_org"
PARSER_VERSION = "1"
HEADER = [
    "slug",
    "title",
    "format",
    "abbreviation",
    "govuk_status",
    "closed_at",
    "parent_organisations",
    "superseding_organisations",
]

log = logging.getLogger(__name__)


def fetch_organisations(client: httpx.Client) -> list[dict]:
    """Every organisation on every page of the API, as returned."""
    results, page = [], 1
    while True:
        body = get_json(client, API_URL, {"page": page})
        results += body["results"]
        if page >= body["pages"]:
            return results
        page += 1


def _slugs(links: list[dict]) -> str:
    return "|".join(sorted(link["id"].rsplit("/", 1)[-1] for link in links))


def write_snapshot(results: list[dict], path: Path) -> Path:
    """Save the fields bronze keeps, one object per organisation, sorted by slug."""
    rows = sorted(
        (
            {
                "slug": r["details"]["slug"],
                "title": r["title"],
                "format": r["format"],
                "abbreviation": r["details"].get("abbreviation") or "",
                "govuk_status": r["details"].get("govuk_status") or "",
                "closed_at": r["details"].get("closed_at") or "",
                "parent_organisations": _slugs(r["parent_organisations"]),
                "superseding_organisations": _slugs(r["superseding_organisations"]),
            }
            for r in results
        ),
        key=lambda row: row["slug"],
    )
    path.parent.mkdir(parents=True, exist_ok=True)
    path.write_text(json.dumps(rows, ensure_ascii=False, indent=0) + "\n")
    return path


@contextmanager
def org_records(path: Path) -> Iterator[Records]:
    """The snapshot's organisations as text records in HEADER's order."""
    rows = json.loads(path.read_text())

    def records() -> Records:
        yield HEADER, "|".join(HEADER)
        for row in rows:
            fields = [row[column] for column in HEADER]
            yield fields, "|".join(fields)

    yield records()


def load_organisations(path: Path, bronze_dir: Path) -> list[LoadResult]:
    """Load one snapshot into bronze, replacing any earlier one."""
    return load_workbook(
        path,
        bronze_dir,
        API_URL,
        era=SOURCE_ERA,
        parser_version=PARSER_VERSION,
        records=org_records,
    )


def main(argv: list[str] | None = None) -> None:
    """Command-line entry point: snapshot the list today and load it."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--landing-dir", type=Path, default=DEFAULT_LANDING_DIR)
    parser.add_argument("--bronze-dir", type=Path, default=DEFAULT_BRONZE_DIR)
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60) as client:
        results = fetch_organisations(client)
    path = write_snapshot(
        results,
        args.landing_dir
        / SOURCE_ERA
        / f"organisations_{dt.date.today():%Y-%m-%d}.json",
    )
    log.info(
        "%d organisations: %s", len(results), load_organisations(path, args.bronze_dir)
    )


if __name__ == "__main__":
    main()
