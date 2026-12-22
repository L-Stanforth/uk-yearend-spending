"""Build the trimmed 2021-22 test fixtures: the in-year returns and the OSCAR I extract.

The in-year fixture keeps five of the zip's CSV members (R01, R03, R11, R12, R13). The
OSCAR I fixture keeps a few Plans rows and every R13 row of one group, which the in-year
R13 also keeps in full, so the era cross-check compares complete figures. Rows keep their
file order and original bytes, so rerunning it on the same sources gives the same zips.

    uv run python scripts/trim_oscar2_fixture.py
"""

import argparse
import logging
import zipfile
from collections.abc import Callable
from pathlib import Path

from uk_yearend_spending.ingest.oscar1 import ENCODING, iter_records, open_member

INYEAR_SOURCE = Path(
    "data/landing/oscar2_inyear_2021-22_2022-11/Transparency_MFO_In_Year_data_2021-22.zip"
)
INYEAR_TARGET = Path(
    "tests/fixtures/oscar2/Transparency_MFO_In_Year_data_2021-22_trimmed.zip"
)
OSCAR1_SOURCE = Path(
    "data/landing/oscar1_2021-22_2022-11/2022_OSCAR_Extract_2021_22.zip"
)
OSCAR1_TARGET = Path("tests/fixtures/oscar1/2022_OSCAR_Extract_2021_22_trimmed.zip")
MEMBERS = {f"MFO-{r}-2021-22.csv" for r in ("R01", "R03", "R11", "R12", "R13")}
# HMT087 is missing from R01 and entirely Locked in R03; DfT and the Home Office are
# Confirmed in these returns.
DEPARTMENTS = {"DFT004.GROUP", "HMT087.GROUP", "HOF034.GROUP"}
# Missing from R01 and entirely Locked in R12 and R13 of the in-year file; Confirmed, with
# Period 0 rows, in OSCAR I's R13.
CROSS_CHECK_GROUP = "WOF091.GROUP"
ROWS_PER_GROUP = 3
EVERY_ROW = ("every row",)

log = logging.getLogger(__name__)

Grouper = Callable[[str, dict[str, str]], tuple[str, ...] | None]


def inyear_group(member: str, row: dict[str, str]) -> tuple[str, ...] | None:
    """The fixture group an in-year row belongs to, or None to leave it out.

    Groups are department x status x month (March or not) x cost type.
    """
    department = row["DEPARTMENT_GROUP_CODE"]
    if member == "MFO-R13-2021-22.csv":
        # The other departments have no OSCAR I rows in the fixture to compare with
        return EVERY_ROW if department == CROSS_CHECK_GROUP else None
    if department not in DEPARTMENTS and not (
        department == CROSS_CHECK_GROUP and member == "MFO-R12-2021-22.csv"
    ):
        return None
    if row["PESA_ECONOMIC_GROUP_CODE"] == "STAFF COSTS":
        cost = "pay"
    elif (
        row["CONTROL_BUDGET_L1_LONG_NAME"] == "DEL"
        and row["ECONOMIC_BUDGET_CODE"] == "RESOURCE"
    ):
        cost = "non-pay RDEL"
    else:
        cost = "other"
    month = "March" if row["MONTH_SHORT_NAME"] == "P12" else "other month"
    return (department, row["STATUS_CODE"], month, cost)


def oscar1_group(member: str, row: dict[str, str]) -> tuple[str, ...] | None:
    """The fixture group an OSCAR I row belongs to, or None to leave it out."""
    if row["DEPARTMENT_GROUP_CODE"] != CROSS_CHECK_GROUP:
        return None
    if row["VERSION_CODE"] == "R13":
        return EVERY_ROW
    if row["VERSION_CODE"] == "PLANS":
        return ("plans",)
    return None


def trim(
    source: Path,
    target: Path,
    members: set[str] | None,
    group: Grouper,
    delimiter: str,
) -> None:
    """Write target with the chosen members of source, each trimmed by group."""
    target.parent.mkdir(parents=True, exist_ok=True)
    with zipfile.ZipFile(source) as zf, zipfile.ZipFile(target, "w") as out:
        for member in zf.infolist():
            if members is not None and member.filename not in members:
                continue
            counts: dict[tuple[str, ...], int] = {}
            with open_member(source, zf, member) as stream:
                records = iter_records(stream, delimiter=delimiter)
                header, header_text = next(records)
                kept = [header_text]
                for fields, raw_text in records:
                    key = group(
                        member.filename, dict(zip(header, fields, strict=False))
                    )
                    if key is None:
                        continue
                    if key == EVERY_ROW or counts.get(key, 0) < ROWS_PER_GROUP:
                        counts[key] = counts.get(key, 0) + 1
                        kept.append(raw_text)
            # A fixed timestamp keeps the zip byte-identical between runs.
            info = zipfile.ZipInfo(member.filename, date_time=(1980, 1, 1, 0, 0, 0))
            info.compress_type = zipfile.ZIP_DEFLATED
            out.writestr(info, "".join(kept).encode(ENCODING))
            log.info(
                "%s: %d rows in %d groups", member.filename, len(kept) - 1, len(counts)
            )
    log.info("Wrote %s, %d bytes", target, target.stat().st_size)


def main() -> None:
    """Write both fixture zips."""
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument("--inyear-source", type=Path, default=INYEAR_SOURCE)
    parser.add_argument("--inyear-target", type=Path, default=INYEAR_TARGET)
    parser.add_argument("--oscar1-source", type=Path, default=OSCAR1_SOURCE)
    parser.add_argument("--oscar1-target", type=Path, default=OSCAR1_TARGET)
    args = parser.parse_args()
    logging.basicConfig(level=logging.INFO, format="%(message)s")

    trim(args.inyear_source, args.inyear_target, MEMBERS, inyear_group, ",")
    trim(args.oscar1_source, args.oscar1_target, None, oscar1_group, "|")


if __name__ == "__main__":
    main()
