"""Download the files in the source lists and load each into bronze.

Each list is named after its source era (sources/oscar1.csv, sources/oscar2_inyear.csv,
sources/oscar2_annual.csv, sources/reference_pesa.csv, sources/reference_pscg.csv), which
picks the loader. Each file lands in data/landing/<era>_<fy>_<release>/, so the same year
from two annual releases never collides. A file already downloaded is not
fetched again and a file already in bronze is not loaded again, so a rerun only
does what is missing.

sources/annual_reports.csv lists departments' annual reports and accounts (PDF). They
are downloaded only, into data/landing/annual_reports_<fy>_<group_code>/: their staff
costs are read by hand into the pay_accounts_check seed (K35).

sources/spend25k.csv lists the £25k spend files, written by ingest.spend25k from GOV.UK.
They land in data/landing/spend25k_<fy>_<group_code>/ and load into bronze as
spend_line_raw (ingest.spend25k_load).

    uv run python -m uk_yearend_spending.ingest.fetch
"""

import argparse
import csv
import logging
import time
from pathlib import Path

import httpx

from uk_yearend_spending.ingest.download import download
from uk_yearend_spending.ingest.oscar1 import (
    DEFAULT_BRONZE_DIR,
    LoadResult,
    load_oscar1_zip,
)
from uk_yearend_spending.ingest.oscar2 import load_annual, load_inyear
from uk_yearend_spending.ingest.reference import (
    load_reference_pesa,
    load_reference_pscg,
)
from uk_yearend_spending.ingest.spend25k_load import load_spend25k

DEFAULT_SOURCES = [
    Path("sources/oscar1.csv"),
    Path("sources/oscar2_inyear.csv"),
    Path("sources/oscar2_annual.csv"),
    Path("sources/reference_pesa.csv"),
    Path("sources/reference_pscg.csv"),
    Path("sources/annual_reports.csv"),
    Path("sources/spend25k.csv"),
]
LOADERS = {
    "oscar1": lambda path, bronze_dir, url: [load_oscar1_zip(path, bronze_dir, url)],
    "oscar2_inyear": load_inyear,
    "oscar2_annual": load_annual,
    "reference_pesa": load_reference_pesa,
    "reference_pscg": load_reference_pscg,
    "annual_reports": lambda path, bronze_dir, url: [],
    "spend25k": load_spend25k,
}
DEFAULT_LANDING_DIR = Path("data/landing")
# GOV.UK access rules (doc 01): a generic User-Agent, one request at a time, a pause.
USER_AGENT = "uk-yearend-spending/0.1"
PAUSE_SECONDS = 1.5

log = logging.getLogger(__name__)


def fetch(
    sources: Path, landing_dir: Path, bronze_dir: Path, client: httpx.Client
) -> list[LoadResult]:
    """Download every file in the source list that is missing, then load it into bronze."""
    load = LOADERS[sources.stem]
    with sources.open(newline="") as f:
        rows = list(csv.DictReader(f))
    results = []
    for row in rows:
        # Annual reports and £25k files have no release; they're kept by department and year
        release = row.get("release") or row["group_code"]
        path = download(
            client,
            row["url"],
            landing_dir / f"{sources.stem}_{row['fy']}_{release}",
            int(row["bytes"]),
            row["sha256"] or None,
            PAUSE_SECONDS,
        )
        started = time.perf_counter()
        loaded = load(path, bronze_dir, row["url"])
        log.info("%s: %s in %.0f s", path.name, loaded, time.perf_counter() - started)
        results.extend(loaded)
    return results


def main(argv: list[str] | None = None) -> None:
    """Command-line entry point: fetch and load everything in the source lists."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--sources", type=Path, nargs="+", default=DEFAULT_SOURCES)
    parser.add_argument("--landing-dir", type=Path, default=DEFAULT_LANDING_DIR)
    parser.add_argument("--bronze-dir", type=Path, default=DEFAULT_BRONZE_DIR)
    args = parser.parse_args(argv)
    logging.basicConfig(
        level=logging.INFO, format="%(asctime)s %(levelname)s %(message)s"
    )
    with httpx.Client(headers={"User-Agent": USER_AGENT}, timeout=60) as client:
        for sources in args.sources:
            fetch(sources, args.landing_dir, args.bronze_dir, client)


if __name__ == "__main__":
    main()
