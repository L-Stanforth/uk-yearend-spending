"""Find every £25k spend file the named departments publish on GOV.UK.

Each department in sources/spend25k_departments.csv is searched by its GOV.UK
organisation through the Search API, and each spend page found is read through the
Content API for its attachments. Every attachment that holds £25k data for a month
(or a run of months) between April 2016 and April 2026 is written to
sources/spend25k.csv, which fetch downloads like the other source lists. April 2026 is
in because K08 compares each year's April with the year before it.

Departments publish in different shapes: a page per month (DfT, DWP), a page per year
holding the months (Home Office, DfE, MoD), one page since 2010 (Cabinet Office), and a
file per arm's length body (MoJ, Home Office). Card spending over £500, glossaries and
notes share the pages and are left out by title. When the same file is attached in
several formats, the one that is easiest to read is kept (CSV first).

    uv run python -m uk_yearend_spending.ingest.spend25k
"""

import argparse
import csv
import logging
import re
import time
from collections.abc import Iterator
from dataclasses import asdict, dataclass
from pathlib import Path

import httpx

from uk_yearend_spending.ingest.fetch import PAUSE_SECONDS, USER_AGENT

DEFAULT_DEPARTMENTS = Path("sources/spend25k_departments.csv")
DEFAULT_MANIFEST = Path("sources/spend25k.csv")
SEARCH_URL = "https://www.gov.uk/api/search.json"
CONTENT_URL = "https://www.gov.uk/api/content"
# Pages are titled "spending over £25,000", "spend over £25,000", "spend greater than
# £25,000" or "transactions over £25000"; each query finds some the others miss.
QUERIES = (
    "spending over £25,000",
    "spend over £25,000",
    "transactions over £25000",
    "over 25000",
)
RETRY_SECONDS = 30
PAGE_FORMATS = {"transparency", "document_collection"}
FIRST_MONTH, LAST_MONTH = (2016, 4), (2026, 4)
NOT_25K = re.compile(
    r"\bgpc\b|procurement card|glossary|abbreviations|technical note"
    r"|field definitions|notes on data|guidance|exemptions|background briefing"
    # Spend control returns: a different, quarterly publication
    r"|spend(ing)? controls?|spend approvals|contingent labour",
    re.IGNORECASE,
)
# Card spending over £500, unless it's on a £25,000 page: DfT titled its 2017 £25k files
# "spending over £500" (they hold every line over £500, as its other £25k files do).
OVER_500 = re.compile(r"£\s?500\b")
# Easiest to read first; a PDF is kept only when it's the only copy (a known gap).
FORMAT_RANK = ("csv", "xlsx", "xls", "ods", "zip", "pdf")

MONTHS = (
    "jan",
    "feb",
    "mar",
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
)
MONTH = r"(jan|feb|mar|apr|may|jun|jul|aug|sep|oct|nov|dec)[a-z]*"
YEAR = r"((?:19|20)\d{2}|\d{2})"

log = logging.getLogger(__name__)

Month = tuple[int, int]


@dataclass(frozen=True)
class SpendFile:
    """One £25k file in the manifest. fy is the financial year of its first month."""

    group_code: str
    fy: str
    period_start: str
    period_end: str
    title: str
    page: str
    url: str
    format: str
    bytes: int
    # Blank: fetch checks the size; bronze records each file's sha256 when it loads it
    sha256: str = ""


def _year(text: str) -> int:
    year = int(text)
    return year + 2000 if year < 100 else year


def _month(name: str) -> int:
    return MONTHS.index(name[:3]) + 1


def _months(t: str) -> tuple[Month, Month] | None:
    if m := re.search(rf"\b{MONTH}\s*(?:{YEAR})?\s+(?:to|and)\s+{MONTH}\s+{YEAR}\b", t):
        first, last, end_year = _month(m[1]), _month(m[3]), _year(m[4])
        start_year = _year(m[2]) if m[2] else end_year - (first > last)
        return (start_year, first), (end_year, last)
    if m := re.search(r"\bfy\s?(\d{2})\d{2}\s*ap\s?(\d{1,2})\b", t):
        month = (int(m[2]) + 2) % 12 + 1
        return ((2000 + int(m[1]) + (month < 4), month),) * 2
    if m := re.search(rf"\b{MONTH}\s*{YEAR}\b", t):
        return ((_year(m[2]), _month(m[1])),) * 2
    if m := re.search(r"\b(20\d{2})\s?(0[1-9]|1[0-2])\b", t):
        return ((int(m[1]), int(m[2])),) * 2
    return None


def _years(t: str) -> tuple[Month, Month] | None:
    if m := re.search(r"\b(20\d{2}) to (20\d{2})\b", t):
        return (int(m[1]), 4), (int(m[2]), 3)
    if m := re.search(r"(?<!\d)(20[12]\d)(?!\d)", t):
        return (int(m[1]), 1), (int(m[1]), 12)
    return None


def parse_period(*texts: str) -> tuple[Month, Month] | None:
    """The first and last month covered, as (year, month) pairs, from the first text that
    names a month, else the first that names only a year.

    Reads "April 2016", "Mar_26", "201304", "January to May 2017", "November and
    December 2016", "April 2016 to March 2017" and the Home Office's accounting periods ("FY1516_AP4" is July 2015); then a
    bare year ("GLAA spending: 2018" is January to December) or "2018 to 2019" (April
    to March). Months come first, so a misspelt month in a title ("Sebtember 2020")
    falls through to the page title rather than to the title's year. None if no date.
    """
    cleaned = [re.sub(r"[_.\-]", " ", text.lower()) for text in texts]
    for parse in (_months, _years):
        for t in cleaned:
            if period := parse(t):
                return period
    return None


def financial_year(month: Month) -> str:
    """The financial year a month falls in: (2017, 3) is 2016-17."""
    start = month[0] - (month[1] < 4)
    return f"{start}-{(start + 1) % 100:02d}"


def file_format(attachment: dict) -> str:
    """The attachment's format from its file name, lower case (csv, xls, ods ...)."""
    name = attachment.get("filename") or attachment["url"]
    return name.rsplit(".", 1)[-1].lower() if "." in name else ""


def spend_files(group_code: str, page: dict) -> Iterator[SpendFile]:
    """The £25k files on one Content API page that fall in the project's months."""
    for attachment in page.get("details", {}).get("attachments", []):
        title = (attachment.get("title") or "").strip()
        if NOT_25K.search(title) or NOT_25K.search(attachment.get("filename") or ""):
            continue
        if OVER_500.search(title) and not re.search(r"25-?000", page["base_path"]):
            continue
        period = parse_period(
            title, attachment.get("filename") or "", page.get("title") or ""
        )
        if period is None:
            log.warning("No month in %r on %s", title, page["base_path"])
            continue
        start, end = period
        if end < FIRST_MONTH or start > LAST_MONTH:
            continue
        yield SpendFile(
            group_code=group_code,
            fy=financial_year(start),
            period_start=f"{start[0]}-{start[1]:02d}",
            period_end=f"{end[0]}-{end[1]:02d}",
            title=title,
            page=page["base_path"],
            url=attachment["url"],
            format=file_format(attachment),
            bytes=attachment.get("file_size") or 0,
        )


def one_format_each(files: list[SpendFile]) -> list[SpendFile]:
    """Keep one format of each file attached in several: the easiest to read.

    Files of the chosen format are all kept, so two different files that share a title
    (MoJ attached two for the Judicial Appointments Commission in August 2020) both stay.
    """

    def rank(file: SpendFile) -> int:
        return (
            FORMAT_RANK.index(file.format)
            if file.format in FORMAT_RANK
            else len(FORMAT_RANK)
        )

    def key(file: SpendFile) -> tuple:
        # "... May 2019 (ODS)" and "... May 2019" are the same file
        title = re.sub(
            r"\(?\b(csv|ods|xlsx?|pdf|excel)\b\)?", "", file.title, flags=re.IGNORECASE
        )
        return (
            file.group_code,
            file.page,
            title.strip(" -").lower(),
            file.period_start,
            file.period_end,
        )

    best: dict[tuple, int] = {}
    for file in files:
        best[key(file)] = min(best.get(key(file), len(FORMAT_RANK)), rank(file))
    kept = [file for file in files if rank(file) == best[key(file)]]
    return sorted(kept, key=lambda f: (f.group_code, f.period_start, f.page, f.url))


def get_json(client: httpx.Client, url: str, params: dict | None = None) -> dict:
    """GET a GOV.UK API URL, pausing after it, with two retries on a dropped connection
    or a 429/5xx: one reset an hour into discovery shouldn't lose the run."""
    for attempt in range(3):
        try:
            response = client.get(url, params=params)
            if response.status_code != 429 and response.status_code < 500:
                break
        except httpx.TransportError:
            if attempt == 2:
                raise
        if attempt < 2:
            log.warning("Retrying %s", url)
            time.sleep(RETRY_SECONDS * (attempt + 1))
    response.raise_for_status()
    time.sleep(PAUSE_SECONDS)
    return response.json()


def search_pages(client: httpx.Client, organisation: str) -> list[str]:
    """Base paths of the organisation's spend pages, from the GOV.UK Search API."""
    paths = set()
    for query in QUERIES:
        params = {
            "q": query,
            "filter_organisations": organisation,
            "count": 1000,
            "fields": "title,link,format",
        }
        for result in get_json(client, SEARCH_URL, params)["results"]:
            title = result["title"].lower()
            if (
                result.get("format") in PAGE_FORMATS
                and "25" in title
                # DWP's 2016 page is "payments over £25,000"; "prompt payment" pages aren't
                and re.search(r"spen|transaction|expenditure|payments over", title)
                # "2025" holds a 25: MoJ's card spending page passes the two tests above
                and not NOT_25K.search(f"{result['link']} {title}")
            ):
                paths.add(result["link"])
    return sorted(paths)


def discover(client: httpx.Client, departments: Path) -> list[SpendFile]:
    """Every £25k file the departments publish in the project's months."""
    files: list[SpendFile] = []
    with departments.open(newline="") as f:
        for department in csv.DictReader(f):
            paths = search_pages(client, department["organisation"])
            found = 0
            for path in paths:
                page = list(
                    spend_files(
                        department["group_code"], get_json(client, CONTENT_URL + path)
                    )
                )
                found += len(page)
                files.extend(page)
            log.info(
                "%s: %d pages, %d files", department["group_code"], len(paths), found
            )
    return one_format_each(files)


def write_manifest(files: list[SpendFile], manifest: Path) -> None:
    """Write the manifest. A re-published file gets a new URL on GOV.UK, so it's a new row."""
    with manifest.open("w", newline="") as f:
        writer = csv.DictWriter(
            f, fieldnames=list(SpendFile.__dataclass_fields__), lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(asdict(file) for file in files)


def main(argv: list[str] | None = None) -> None:
    """Command-line entry point: rediscover the files and rewrite the manifest."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--departments", type=Path, default=DEFAULT_DEPARTMENTS)
    parser.add_argument("--manifest", type=Path, default=DEFAULT_MANIFEST)
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60) as client:
        files = discover(client, args.departments)
    write_manifest(files, args.manifest)
    log.info("Wrote %d files to %s", len(files), args.manifest)


if __name__ == "__main__":
    main()
