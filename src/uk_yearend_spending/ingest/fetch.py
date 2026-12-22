"""Download the OSCAR files in the source lists and load each into bronze.

Each list is named after its source era (sources/oscar1.csv, sources/oscar2_inyear.csv),
which picks the loader. Each file lands in data/landing/<era>_<fy>_<release>/, so the
same year from two annual releases never collides. A file already downloaded is not
fetched again and a file already in bronze is not loaded again, so a rerun only
does what is missing.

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
from uk_yearend_spending.ingest.oscar2 import load_inyear

DEFAULT_SOURCES = [Path("sources/oscar1.csv"), Path("sources/oscar2_inyear.csv")]
LOADERS = {
    "oscar1": lambda path, bronze_dir, url: [load_oscar1_zip(path, bronze_dir, url)],
    "oscar2_inyear": load_inyear,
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
    for i, row in enumerate(rows):
        if i:
            time.sleep(PAUSE_SECONDS)
        path = download(
            client,
            row["url"],
            landing_dir / f"{sources.stem}_{row['fy']}_{row['release']}",
            int(row["bytes"]),
            row["sha256"] or None,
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
        for i, sources in enumerate(args.sources):
            if i:
                time.sleep(PAUSE_SECONDS)
            fetch(sources, args.landing_dir, args.bronze_dir, client)


if __name__ == "__main__":
    main()
