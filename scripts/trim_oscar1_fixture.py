"""Build the trimmed OSCAR I test fixture from the full 2019-20 extract that dbt reads.

Keeps the header and the first few rows of each group below, in file order, with
their original bytes, so rerunning it on the same source gives the same zip.

    uv run python scripts/trim_oscar1_fixture.py
"""

import argparse
import logging
import zipfile
from pathlib import Path

from uk_yearend_spending.ingest.oscar1 import ENCODING, iter_records, open_member

SOURCE = Path("data/landing/oscar1_2019-20_2022-11/2022_OSCAR_Extract_2019_20.zip")
TARGET = Path("tests/fixtures/oscar1/2022_OSCAR_Extract_2019_20_trimmed.zip")
DEPARTMENTS = {"HOF034.GROUP", "DFT004.GROUP"}
VERSIONS = {"PLANS", "R11", "R12", "R13"}
ROWS_PER_GROUP = 5

log = logging.getLogger(__name__)


def group(row: dict[str, str], raw_text: str) -> tuple[str, ...] | None:
    """The fixture group a row belongs to, or None to leave it out."""
    if row["STATUS_CODE"] != "CONFIRMED":
        return ("status", row["STATUS_CODE"])
    if row["TYPE_CODE"] == "TYPE_BUDEX":
        return ("budget exchange",)
    if "\n" in raw_text.rstrip("\r\n"):
        return ("multi-line",)
    if (
        row["DEPARTMENT_GROUP_CODE"] not in DEPARTMENTS
        or row["VERSION_CODE"] not in VERSIONS
    ):
        return None
    month = row["MONTH_SHORT_NAME"]
    if month.startswith("Period 0"):
        month = "Period 0"
    elif not month.startswith("Mar-"):
        month = "other month"
    if row["PESA_ECONOMIC_GROUP_CODE"] == "STAFF COSTS":
        cost = "pay"
    elif (
        row["CONTROL_BUDGET_L0_LONG_NAME"] == "DEPARTMENTAL EXPENDITURE LIMITS"
        and row["ECONOMIC_BUDGET_CODE"] == "RESOURCE"
    ):
        cost = "non-pay RDEL"
    else:
        cost = "other"
    return (row["DEPARTMENT_GROUP_CODE"], row["VERSION_CODE"], month, cost)


def main() -> None:
    """Write the fixture zip."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--source", type=Path, default=SOURCE)
    parser.add_argument("--target", type=Path, default=TARGET)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    counts: dict[tuple[str, ...], int] = {}
    with zipfile.ZipFile(args.source) as zf:
        (member,) = zf.infolist()
        with open_member(args.source, zf, member) as stream:
            records = iter_records(stream)
            header, header_text = next(records)
            kept = [header_text]
            for fields, raw_text in records:
                key = group(dict(zip(header, fields, strict=False)), raw_text)
                if key is not None and counts.get(key, 0) < ROWS_PER_GROUP:
                    counts[key] = counts.get(key, 0) + 1
                    kept.append(raw_text)

    # A fixed timestamp keeps the zip byte-identical between runs.
    info = zipfile.ZipInfo(member.filename, date_time=(1980, 1, 1, 0, 0, 0))
    info.compress_type = zipfile.ZIP_DEFLATED
    args.target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(args.target, "w") as out:
        out.writestr(info, "".join(kept).encode(ENCODING))
    log.info(
        "Wrote %s: %d rows in %d groups, %d bytes",
        args.target,
        len(kept) - 1,
        len(counts),
        args.target.stat().st_size,
    )


if __name__ == "__main__":
    main()
