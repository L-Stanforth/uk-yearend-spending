"""Recompute the headline numbers independently and check them against the marts and the ADRs.

Phase 3 review. Each headline is recomputed in Python, following doc 03's definitions rather than
the dbt SQL, then compared with the figure the ADR quotes, at the ADR's own precision, and with the
mart as published in the data release where the mart holds it. Most start from the layer below the
mart; K09, K14 and K16 start from the mart's own rows. The £25k line-level tables are never
released (ADR 0007), so K20 to K22 and K25 read the local warehouse. Exits 1 if anything differs.

    uv run python scripts/validate_headlines.py > docs/reviews/phase-3-headline-checks.md
"""

import argparse
import math
import statistics
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass
from operator import itemgetter
from pathlib import Path

import duckdb

MONTHS = [
    "apr",
    "may",
    "jun",
    "jul",
    "aug",
    "sep",
    "oct",
    "nov",
    "dec",
    "jan",
    "feb",
    "mar",
]
COVID_YEARS = {"2020-21", "2021-22"}
SHORT = {
    "CAB010": "CO",
    "DFT004": "DfT",
    "DWP032": "DWP",
    "HMR041": "HMRC",
    "HOF034": "HO",
    "MOD017": "MoD",
    "MOJ047": "MoJ",
}


# Not None: a mart value that comes back null has to fail its check
NO_MART = object()


@dataclass
class Check:
    claim: str
    source: str
    quoted: str | None
    mart: object
    recomputed: object
    show: Callable[[object], str] = str

    def mart_matches(self) -> bool:
        if isinstance(self.recomputed, float) and self.mart is not None:
            return math.isclose(
                float(self.mart), self.recomputed, rel_tol=1e-9, abs_tol=1e-9
            )
        return self.mart == self.recomputed

    def quote_matches(self) -> bool | None:
        return (
            None if self.quoted is None else self.show(self.recomputed) == self.quoted
        )


def rows(con: duckdb.DuckDBPyConnection, sql: str) -> list[dict]:
    result = con.execute(sql)
    names = [d[0] for d in result.description]
    return [dict(zip(names, r, strict=True)) for r in result.fetchall()]


def ratio(num: float, den: float) -> float | None:
    return num / den if den > 0 and num > 0 else None


def next_fy(fy: str) -> str:
    start = int(fy[:4]) + 1
    return f"{start}-{str(start + 1)[2:]}"


def dp(n: int) -> Callable[[object], str]:
    return lambda x: f"{x:.{n}f}".replace("-", "−")


def pct(n: int, signed: bool = False) -> Callable[[object], str]:
    return lambda x: f"{100 * x:{'+' if signed else ''}.{n}f}%".replace("-", "−")


def bn(x: object) -> str:
    return f"£{x / 1e9:.1f}bn"


# Q1b: the spike test (doc 03 K31 to K36) from int_spike_test_department_year


def slice_ratio(years: list[dict], slice_: str, month: int) -> float:
    """Pooled ratio of sums for one month against the mean of the other months among 1 to 11."""
    others = [m for m in range(11) if m != month]
    num = sum(float(y[f"{slice_}_{MONTHS[month]}_gbp"]) for y in years)
    base = sum(
        sum(float(y[f"{slice_}_{MONTHS[m]}_gbp"]) for m in others) / len(others)
        for y in years
    )
    return num / base


def excess(years: list[dict], month: int) -> float:
    return slice_ratio(years, "non_pay", month) - slice_ratio(years, "pay", month)


def spike_test(variant_rows: list[dict]) -> dict:
    gate = defaultdict(list)
    for row in variant_rows:
        if row["is_in_gate"]:
            gate[row["group_code"]].append(row)
    departments = {}
    for group, years in gate.items():
        march = excess(years, 11)
        rank = sum(march > excess(years, m) for m in range(11))
        departments[group] = {
            "valid": len(years) >= 3,
            "excess": march,
            "rank": rank,
            "pass": len(years) >= 3 and march > 0 and rank >= 10,
        }
    valid = [g for g, d in departments.items() if d["valid"]]
    pooled = excess([y for g in valid for y in gate[g]], 11)
    passing = sum(departments[g]["pass"] for g in valid)
    if pooled < 0.05:
        outcome = "Bookkeeping"
    elif len(valid) >= 8 and passing >= 6:
        outcome = "Non-pay-specific March excess"
    else:
        outcome = "Mixed"
    return {
        "departments": departments,
        "pooled": pooled,
        "valid": len(valid),
        "passing": passing,
        "outcome": outcome,
    }


def spike_checks(con: duckdb.DuckDBPyConnection) -> list[Check]:
    inputs = rows(con, "SELECT * FROM int_spike_test_department_year")
    mart = rows(con, "SELECT * FROM mart_spike_test")
    # ADR 0013's table, and ADR 0015's unclassified income variant
    quoted = {
        "headline": ("−0.105", 10, 7, "Bookkeeping"),
        "without_dhsc_and_dfe": ("0.380", 8, 7, "Non-pay-specific March excess"),
        "without_dft_2019_20": ("−0.113", 10, 6, "Bookkeeping"),
        "final_return": ("−0.155", 10, 6, "Bookkeeping"),
        "pay_excluding_esa_p2": ("−0.106", 10, 7, "Bookkeeping"),
        "provision_utilisation_kept_in": ("−0.097", 10, 6, "Bookkeeping"),
        "unclassified_income_excluded": ("−0.104", 10, 6, "Bookkeeping"),
    }
    checks = []
    for variant, (q_excess, q_valid, q_pass, q_outcome) in quoted.items():
        result = spike_test([r for r in inputs if r["variant"] == variant])
        if variant == "headline":
            headline = result
        m = {r["group_code"]: r for r in mart if r["variant"] == variant}
        pooled_row = m["all"]
        source = "ADR 0015" if variant == "unclassified_income_excluded" else "ADR 0013"
        checks += [
            Check(
                f"K36 {variant}: pooled excess",
                source,
                q_excess,
                pooled_row["excess_mar"],
                result["pooled"],
                dp(3),
            ),
            Check(
                f"K36 {variant}: valid departments",
                source,
                None if q_valid is None else str(q_valid),
                pooled_row["valid_department_count"],
                result["valid"],
            ),
            Check(
                f"K36 {variant}: passing departments",
                source,
                None if q_pass is None else str(q_pass),
                pooled_row["passing_department_count"],
                result["passing"],
            ),
            Check(
                f"K36 {variant}: outcome",
                source,
                q_outcome,
                pooled_row["spike_test_outcome"],
                result["outcome"],
            ),
        ]
        for group, dept in result["departments"].items():
            row = m[group]
            same = (
                math.isclose(float(row["excess_mar"]), dept["excess"], rel_tol=1e-9)
                and row["placebo_rank"] == dept["rank"]
                and row["is_pass"] == dept["pass"]
            )
            if not same:
                checks.append(
                    Check(
                        f"K34 {variant} {group}: excess, rank, pass",
                        source,
                        None,
                        (row["excess_mar"], row["placebo_rank"], row["is_pass"]),
                        (dept["excess"], dept["rank"], dept["pass"]),
                    )
                )
    checks.append(
        Check(
            "K34 headline: departments passing",
            "ADR 0013",
            "CO, DfT, DWP, HMRC, HO, MoD, MoJ",
            NO_MART,
            ", ".join(
                sorted(
                    (
                        SHORT.get(g, g)
                        for g, d in headline["departments"].items()
                        if d["pass"]
                    ),
                    key=str.lower,
                )
            ),
        )
    )
    for group, q in (("DOH033", "−0.163"), ("DFE022", "−0.424")):
        checks.append(
            Check(
                f"K33b headline {group}: March excess",
                "ADR 0013",
                q,
                next(
                    r["excess_mar"]
                    for r in mart
                    if r["variant"] == "headline" and r["group_code"] == group
                ),
                headline["departments"][group]["excess"],
                dp(3),
            )
        )
    # One layer down: the headline's March inputs against first-reported monthly outturn (RDEL)
    (diff,) = con.execute(
        """SELECT COUNT(*) FROM int_spike_test_department_year AS s
        JOIN int_oscar_month_outturn AS p ON s.group_code = p.group_code AND s.fy = p.fy
            AND p.control_budget = 'RDEL' AND p.cost_type = 'pay' AND p.fiscal_month = 12
        JOIN int_oscar_month_outturn AS n ON s.group_code = n.group_code AND s.fy = n.fy
            AND n.control_budget = 'RDEL' AND n.cost_type = 'non-pay' AND n.fiscal_month = 12
        WHERE s.variant = 'headline' AND s.is_in_gate
            AND (s.pay_mar_gbp <> p.amount_first_reported_gbp OR s.non_pay_mar_gbp <> n.amount_first_reported_gbp)"""
    ).fetchone()
    checks.append(
        Check(
            "K36 headline inputs: March rows differing from first-reported outturn",
            "doc 03 K03b",
            "0",
            0,
            diff,
        )
    )
    return checks


# Q1b: the wording rule (doc 03 K36, ADR 0025) from int_wording_rule_department_year


def wording_checks(con: duckdb.DuckDBPyConnection) -> list[Check]:
    inputs = rows(con, "SELECT * FROM int_wording_rule_department_year")
    mart = {r["variant"]: r for r in rows(con, "SELECT * FROM mart_wording_rule")}
    quoted = {
        "headline": ("10", "26", "0.171", "0.280", "−0.109"),
        "with_covid_years": ("17", "37", "0.123", "0.374", "−0.252"),
    }
    checks = []
    for variant, q in quoted.items():
        years = [
            r
            for r in inputs
            if (
                r["is_in_gate"]
                or (
                    variant == "with_covid_years"
                    and r["gate_exclusion_reason"] == "COVID regime"
                )
            )
            and (variant == "with_covid_years" or r["fy"] <= "2019-20")
            and r["forecast_underspend_at_r_se_gbp"] is not None
            and r["carry_forward_limit_gbp"] is not None
        ]
        groups = {True: [], False: []}
        for r in years:
            groups[
                r["forecast_underspend_at_r_se_gbp"] > r["carry_forward_limit_gbp"]
            ].append(r)

        def pooled(side: list[dict]) -> float:
            non_pay = sum(float(r["non_pay_mar_gbp"]) for r in side) / sum(
                float(r["non_pay_run_rate_gbp"]) for r in side
            )
            pay = sum(float(r["pay_mar_gbp"]) for r in side) / sum(
                float(r["pay_run_rate_gbp"]) for r in side
            )
            return non_pay - pay

        above, below = pooled(groups[True]), pooled(groups[False])
        row = mart[variant]
        checks += [
            Check(
                f"Wording rule {variant}: above the limit",
                "ADR 0025",
                q[0],
                row["above_count"],
                len(groups[True]),
            ),
            Check(
                f"Wording rule {variant}: at or below",
                "ADR 0025",
                q[1],
                row["at_or_below_count"],
                len(groups[False]),
            ),
            Check(
                f"Wording rule {variant}: excess above",
                "ADR 0025",
                q[2],
                row["above_excess"],
                above,
                dp(3),
            ),
            Check(
                f"Wording rule {variant}: excess at or below",
                "ADR 0025",
                q[3],
                row["below_excess"],
                below,
                dp(3),
            ),
            Check(
                f"Wording rule {variant}: gap",
                "ADR 0025",
                q[4],
                row["excess_gap"],
                above - below,
                dp(3),
            ),
            Check(
                f"Wording rule {variant}: wording",
                "ADR 0025",
                "not linked to the carry-forward position",
                row["wording"],
                "insufficient data"
                if min(len(groups[True]), len(groups[False])) < 8
                else "behaviour"
                if above - below >= 0.10
                else "not linked to the carry-forward position",
            ),
        ]
    return checks


# Q2 and Q3: budget benchmark, implausible returns and forecast accuracy


def budget_forecast_checks(con: duckdb.DuckDBPyConnection) -> list[Check]:
    bench = rows(
        con,
        "SELECT group_code, fy, control_budget, published_gbp, oscar_gbp, is_within_tolerance"
        " FROM mart_budget_benchmark",
    )
    within = [
        abs(float(r["oscar_gbp"]) - float(r["published_gbp"]))
        <= max(0.01 * abs(float(r["published_gbp"])), 50e6)
        for r in bench
    ]
    outside = rows(
        con,
        "SELECT group_code, fy, control_budget FROM mart_budget_outturn WHERE plan_check = 'outside'",
    )
    (limits,) = con.execute("SELECT COUNT(*) FROM estimates_limits").fetchone()
    key = itemgetter("group_code", "fy", "control_budget")
    checks = [
        Check(
            "K09 benchmark: published figures matching",
            "ADR 0023",
            "131",
            sum(r["is_within_tolerance"] for r in bench),
            sum(within),
        ),
        Check("K09 benchmark: figures compared", "ADR 0023", "140", len(bench), limits),
        Check(
            "K11–K13: control totals outside the benchmark",
            "ADR 0023",
            "7",
            sorted(key(r) for r in outside),
            sorted({key(r) for r, ok in zip(bench, within, strict=True) if not ok}),
            lambda x: str(len(x)),
        ),
    ]
    imp = rows(con, "SELECT * FROM int_oscar_return_implausible")
    recomputed = 0
    for r in imp:
        full, first, second = (
            None if v is None else float(v)
            for v in (
                r["full_year_gbp"],
                r["first_compared_gbp"],
                r["second_compared_gbp"],
            )
        )
        if full is None or first is None or second is None:
            continue
        off = all(
            abs(full) > 10 * abs(c) or abs(full) < abs(c) / 10 for c in (first, second)
        )
        recomputed += off and max(abs(full), abs(first), abs(second)) >= 100e6
    checks.append(
        Check(
            "K14: implausible forecast returns nulled",
            "ADR 0037",
            "17",
            sum(bool(r["is_implausible"]) for r in imp),
            recomputed,
        )
    )
    acc = rows(
        con, "SELECT * FROM mart_forecast_accuracy WHERE is_named_10 AND is_included"
    )
    funnel = {
        (r["control_budget"], r["horizon_months"]): r
        for r in rows(con, "SELECT * FROM mart_forecast_funnel WHERE pool = 'named_10'")
    }
    points = defaultdict(list)
    for r in acc:
        measured = (
            not r["is_null_return"]
            and not r["is_implausible"]
            and r["forecast_gbp"] is not None
            and r["actual_gbp"] is not None
            and float(r["actual_gbp"]) >= 100e6
        )
        if measured:
            points[r["control_budget"], r["horizon_months"]].append(
                (float(r["forecast_gbp"]) - float(r["actual_gbp"]))
                / float(r["actual_gbp"])
            )
    quoted = {
        ("RDEL", 12, "bias"): "−3.1%",
        ("RDEL", 0, "bias"): "+0.5%",
        ("RDEL", 12, "mape"): "8.9%",
        ("RDEL", 0, "mape"): "1.0%",
        ("CDEL", 12, "mape"): "18.9%",
        ("CDEL", 0, "mape"): "1.6%",
    }
    mismatched = 0
    for key, errors in sorted(points.items()):
        bias, mape = statistics.fmean(errors), statistics.fmean(abs(e) for e in errors)
        f = funnel.get(key)
        if (
            f is None
            or not math.isclose(float(f["bias"]), bias, rel_tol=1e-9, abs_tol=1e-12)
            or not math.isclose(float(f["mape"]), mape, rel_tol=1e-9)
        ):
            mismatched += 1
        for measure, value, show in (
            ("bias", bias, pct(1, True)),
            ("mape", mape, pct(1)),
        ):
            if (*key, measure) in quoted:
                checks.append(
                    Check(
                        f"K16 named 10 {key[0]} {measure} at {key[1]} months",
                        "ADR 0024",
                        quoted[(*key, measure)],
                        f[measure] if f else None,
                        value,
                        show,
                    )
                )
    checks.append(
        Check(
            "K16 named 10: funnel points differing from the recompute",
            "ADR 0024",
            "0",
            0,
            mismatched + len(set(funnel) - set(points)),
        )
    )
    return checks


# Q1: cash vs accruals (doc 03 K07, K08, K28, K30; ADR 0030) from the monthly tables


def cash_checks(con: duckdb.DuckDBPyConnection) -> list[Check]:
    cash, acc = defaultdict(dict), defaultdict(dict)
    for r in rows(
        con, "SELECT group_code, fy, fiscal_month, cash_gbp FROM int_cash_month"
    ):
        cash[r["group_code"], r["fy"]][r["fiscal_month"]] = float(r["cash_gbp"])
    for r in rows(
        con,
        "SELECT group_code, fy, fiscal_month, comparable_gbp FROM int_comparable_accruals_month",
    ):
        acc[r["group_code"], r["fy"]][r["fiscal_month"]] = float(r["comparable_gbp"])
    mart = {
        (r["group_code"], r["fy"]): r
        for r in rows(con, "SELECT * FROM mart_cash_comparison")
    }

    def run_rate(months: dict) -> float:
        return sum(months[m] for m in range(1, 12)) / 11

    out = {}
    for key in mart:
        c, a = cash.get(key, {}), acc.get(key, {})
        full = len(c) == 12 and len(a) == 12
        k28 = (
            sum(c.values()) / sum(a.values()) if full and sum(a.values()) > 0 else None
        )
        comparable = k28 is not None and 0.5 <= k28 <= 2.0
        nxt = cash.get((key[0], next_fy(key[1])), {})
        out[key] = {
            "k28": k28,
            "comparable": comparable,
            "k07": ratio(c[12], run_rate(c)) if comparable else None,
            "k30": ratio(a[12], run_rate(a)) if comparable else None,
            "k08": ratio(nxt[1], run_rate(c)) if comparable and 1 in nxt else None,
            "cash_mar": c.get(12),
            "cash_rr": run_rate(c) if full else None,
            "acc_mar": a.get(12),
            "acc_rr": run_rate(a) if full else None,
            "cash_apr_next": nxt.get(1),
        }
    differing = sum(
        not all(
            (out[k][name] is None and mart[k][col] is None)
            or (
                out[k][name] is not None
                and mart[k][col] is not None
                and math.isclose(out[k][name], float(mart[k][col]), rel_tol=1e-9)
            )
            for name, col in (
                ("k07", "k07_cash_march_index"),
                ("k08", "k08_cash_april_index"),
                ("k30", "k30_accruals_march_index"),
            )
        )
        or out[k]["comparable"] != bool(mart[k]["is_comparable"])
        for k in mart
    )
    comp = [v for v in out.values() if v["comparable"]]
    both = [v for v in comp if v["k07"] is not None and v["k30"] is not None]
    k08s = [v for v in out.values() if v["k08"] is not None]

    def median(name: str, exclude_covid: bool = False) -> float:
        return statistics.median(
            v[name]
            for k, v in out.items()
            if v[name] is not None and not (exclude_covid and k[1] in COVID_YEARS)
        )

    def pooled(name: str, num: str, den: str) -> float:
        # Only rows whose index is defined (ADR 0004, ADR 0020)
        picked = [v for v in out.values() if v[name] is not None]
        return sum(v[num] for v in picked) / sum(v[den] for v in picked)

    dhsc = ("DOH033", "2021-22")
    return [
        Check(
            "K28: department-years with matched cash",
            "ADR 0041",
            "101",
            len(mart),
            sum("2016-17" <= fy <= "2025-26" for _, fy in cash),
        ),
        Check(
            "K28: comparable department-years",
            "ADR 0041",
            "57",
            sum(bool(r["is_comparable"]) for r in mart.values()),
            len(comp),
        ),
        Check(
            "K28: DHSC 2021-22 coverage",
            "ADR 0035",
            None,
            mart[dhsc]["k28_coverage"],
            out[dhsc]["k28"],
            dp(3),
        ),
        Check(
            "K07–K30: rows, comparable, differing from the recompute",
            "doc 03",
            "0",
            0,
            differing,
        ),
        Check(
            "K30 > K07: rows",
            "ADR 0041",
            "45",
            NO_MART,
            sum(v["k30"] > v["k07"] for v in both),
        ),
        Check("K30 > K07: out of", "ADR 0041", "54", NO_MART, len(both)),
        Check(
            "K08 > 1: rows", "ADR 0041", "43", NO_MART, sum(v["k08"] > 1 for v in k08s)
        ),
        Check("K08: rows with a value", "ADR 0041", "56", NO_MART, len(k08s)),
        Check("K07 median", "ADR 0041", "1.25", NO_MART, median("k07"), dp(2)),
        Check("K08 median", "ADR 0041", "1.23", NO_MART, median("k08"), dp(2)),
        Check("K30 median", "ADR 0041", "1.49", NO_MART, median("k30"), dp(2)),
        Check(
            "K07 median without COVID years",
            "ADR 0041",
            "1.20",
            NO_MART,
            median("k07", True),
            dp(2),
        ),
        Check(
            "K08 median without COVID years",
            "ADR 0041",
            "1.25",
            NO_MART,
            median("k08", True),
            dp(2),
        ),
        Check(
            "K30 median without COVID years",
            "ADR 0041",
            "1.46",
            NO_MART,
            median("k30", True),
            dp(2),
        ),
        Check(
            "K07 pooled",
            "ADR 0041",
            "1.14",
            NO_MART,
            pooled("k07", "cash_mar", "cash_rr"),
            dp(2),
        ),
        Check(
            "K08 pooled",
            "ADR 0041",
            "1.32",
            NO_MART,
            pooled("k08", "cash_apr_next", "cash_rr"),
            dp(2),
        ),
        Check(
            "K30 pooled",
            "ADR 0041",
            "1.26",
            NO_MART,
            pooled("k30", "acc_mar", "acc_rr"),
            dp(2),
        ),
    ]


# Q4: what gets bought in March (doc 03 K20 to K22, ADR 0031) from the private-sector £25k lines


def hhi(amounts: dict) -> float | None:
    clipped = {s: max(v, 0.0) for s, v in amounts.items()}
    total = sum(clipped.values())
    return (
        None if total <= 0 else sum((v / total) ** 2 for v in clipped.values()) * 10_000
    )


def march_checks(
    wh: duckdb.DuckDBPyConnection, con: duckdb.DuckDBPyConnection
) -> list[Check]:
    complete = {
        (r["group_code"], r["fy"])
        for r in rows(
            con, "SELECT group_code, fy FROM mart_data_quality WHERE k23_coverage = 1"
        )
    }
    cats = defaultdict(lambda: [0.0, 0.0])
    suppliers = defaultdict(lambda: defaultdict(float))
    large = [0, 0]
    for group, fy, month, amount, supplier, category in wh.execute(
        "SELECT group_code, fy, fiscal_month, amount_gbp, supplier_norm, category FROM int_private_spend_line"
    ).fetchall():
        if (group, fy) not in complete:
            continue
        amount = float(amount)
        cats[group, fy, category][month == 12] += amount
        if supplier:
            suppliers[group, fy, month][supplier] += amount
            suppliers["all", fy, month][supplier] += amount
        if amount >= 1e6:
            large[month == 12] += 1
    excess = {k: march - apr_feb / 11 for k, (apr_feb, march) in cats.items()}
    dept_excess = defaultdict(float)
    for (group, fy, _), e in excess.items():
        dept_excess[group, fy] += e
    by_cat = defaultdict(float)
    index = defaultdict(lambda: [0.0, 0.0])
    for (group, fy, cat), (apr_feb, march) in cats.items():
        by_cat[cat] += excess[group, fy, cat]
        # Pooled only where the category's index is defined (ADR 0004, ADR 0020)
        if march > 0 and apr_feb > 0:
            index[cat][0] += march
            index[cat][1] += apr_feb / 11
    top_index = sorted(((m / r, c) for c, (m, r) in index.items()), reverse=True)

    delta, delta_pooled = {}, {}
    for group, fy in complete | {("all", fy) for _, fy in complete}:
        monthly = [hhi(suppliers[group, fy, m]) for m in range(1, 12)]
        march = hhi(suppliers[group, fy, 12])
        pooled = defaultdict(float)
        for m in range(1, 12):
            for s, v in suppliers[group, fy, m].items():
                pooled[s] += v
        if march is not None and None not in monthly:
            delta[group, fy] = march - statistics.fmean(monthly)
            delta_pooled[group, fy] = march - hhi(pooled)
    mart_hhi = {
        (r["scope"], r["fy"]): r for r in rows(con, "SELECT * FROM mart_concentration")
    }
    mart_delta = {key: r["k21_delta_hhi"] for key, r in mart_hhi.items()}
    conc_diff = sum(
        not (
            (mart_delta.get(key) is None and key not in delta)
            or (
                key in delta
                and mart_delta.get(key) is not None
                and math.isclose(
                    mart_delta[key], delta[key], rel_tol=1e-6, abs_tol=1e-6
                )
            )
        )
        for key in mart_delta.keys() | delta.keys()
    )
    depts = [k for k in delta if k[0] != "all"]
    # K25 from the sector lines: value counted either way, with a sector other than unclassified, over
    # the named 10's department-years
    scope = {
        (r["group_code"], r["fy"])
        for r in rows(con, "SELECT group_code, fy FROM mart_data_quality")
    }
    value = classified = 0.0
    for group, fy, total, named in wh.execute(
        "SELECT group_code, fy, SUM(ABS(amount_gbp)),"
        " SUM(ABS(amount_gbp)) FILTER (WHERE supplier_norm <> '' AND recipient_sector <> 'unclassified')"
        " FROM int_spend_line_sector GROUP BY ALL"
    ).fetchall():
        if (group, fy) in scope:
            value += float(total)
            classified += float(named or 0)
    k25 = classified / value
    k25_mart = con.execute(
        "SELECT SUM(classified_value_gbp) / SUM(spend_value_gbp) FROM mart_data_quality"
    ).fetchone()[0]
    mart_excess = dict(
        con.execute(
            "SELECT category, SUM(march_excess_gbp)::DOUBLE FROM mart_march_detail"
            " WHERE is_complete_year GROUP BY category"
        ).fetchall()
    )
    mart_large = con.execute(
        "SELECT SUM(large_payments_march), SUM(large_payments_apr_feb) FROM mart_march_detail WHERE is_complete_year"
    ).fetchone()
    return [
        Check(
            "K20: complete department-years", "ADR 0041", "91", NO_MART, len(complete)
        ),
        Check(
            "K20: with a March excess to share",
            "ADR 0041",
            "78",
            NO_MART,
            sum(e > 0 for e in dept_excess.values()),
        ),
        Check(
            "K20: March excess, private-sector cash",
            "ADR 0041",
            "£10.9bn",
            sum(mart_excess.values()),
            sum(excess.values()),
            bn,
        ),
        Check(
            "K20: transport services excess",
            "ADR 0041",
            "£1.9bn",
            mart_excess["transport services"],
            by_cat["transport services"],
            bn,
        ),
        Check(
            "K20: construction and capital works excess",
            "ADR 0041",
            "£1.8bn",
            mart_excess["construction and capital works"],
            by_cat["construction and capital works"],
            bn,
        ),
        Check(
            "K20: IT and digital excess",
            "ADR 0041",
            "£1.1bn",
            mart_excess["IT and digital"],
            by_cat["IT and digital"],
            bn,
        ),
        Check(
            "K20: highest index",
            "ADR 0041",
            "research and development 2.67",
            NO_MART,
            f"{top_index[0][1]} {top_index[0][0]:.2f}",
        ),
        Check(
            "K20: second highest index",
            "ADR 0041",
            "supplies and inventory 2.20",
            NO_MART,
            f"{top_index[1][1]} {top_index[1][0]:.2f}",
        ),
        Check("K21: rows differing from the recompute", "doc 03", "0", 0, conc_diff),
        Check(
            "K21: department-years less concentrated in March",
            "ADR 0041",
            "71",
            NO_MART,
            sum(delta[k] < 0 for k in depts),
        ),
        Check(
            "K21: department-years with a ΔHHI", "ADR 0041", "91", NO_MART, len(depts)
        ),
        Check(
            "K21: median ΔHHI",
            "ADR 0041",
            "−88",
            NO_MART,
            statistics.median(delta[k] for k in depts),
            dp(0),
        ),
        Check(
            "K21: median March − pooled HHI",
            "ADR 0031",
            None,
            statistics.median(
                mart_hhi[k]["hhi_march"] - mart_hhi[k]["hhi_apr_feb_pooled"]
                for k in depts
            ),
            statistics.median(delta_pooled[k] for k in depts),
            lambda x: f"{x:+.0f}",
        ),
        Check(
            "K21: all departments, 2025-26 ΔHHI",
            "site page 1",
            None,
            mart_delta[("all", "2025-26")],
            delta.get(("all", "2025-26")),
            dp(1),
        ),
        Check(
            "K25: classified share, all departments and years",
            "ADR 0043",
            "0.982",
            k25_mart,
            k25,
            dp(3),
        ),
        Check(
            "K22: March lines of £1m or more",
            "ADR 0041",
            "5,998",
            mart_large[0],
            large[1],
            lambda x: f"{x:,}",
        ),
        Check(
            "K22: April–February lines ÷ 11",
            "ADR 0041",
            "4,603",
            mart_large[1] / 11,
            large[0] / 11,
            lambda x: f"{x:,.0f}",
        ),
    ]


def main() -> None:
    parser = argparse.ArgumentParser(description=__doc__.splitlines()[0])
    parser.add_argument(
        "--release-dir", type=Path, default=Path("data/release/data-2026-11-r4")
    )
    parser.add_argument("--warehouse", type=Path, default=Path("data/warehouse.duckdb"))
    args = parser.parse_args()
    con = duckdb.connect()
    for path in sorted(args.release_dir.glob("warehouse__*.parquet")):
        name = path.stem.removeprefix("warehouse__")
        con.execute(f"CREATE VIEW {name} AS SELECT * FROM read_parquet('{path}')")
    with duckdb.connect(str(args.warehouse), read_only=True) as wh:
        checks = (
            spike_checks(con)
            + wording_checks(con)
            + budget_forecast_checks(con)
            + cash_checks(con)
            + march_checks(wh, con)
        )
    print(f"Release `{args.release_dir.name}`; £25k lines from the local warehouse.\n")
    print(
        "| Claim | Source | Quoted | Recomputed | Mart = recompute | Quote = recompute |"
    )
    print("|---|---|---|---|---|---|")
    for c in checks:
        mart = (
            "—"
            if c.mart is NO_MART
            else ("yes" if c.mart_matches() else f"**no** (mart {c.mart})")
        )
        quote = {None: "—", True: "yes", False: "**no**"}[c.quote_matches()]
        shown = "null" if c.recomputed is None else c.show(c.recomputed)
        print(
            f"| {c.claim} | {c.source} | {c.quoted or '—'} | {shown} | {mart} | {quote} |"
        )
    failed = sum(
        (c.mart is not NO_MART and not c.mart_matches()) or c.quote_matches() is False
        for c in checks
    )
    print(f"\n{len(checks)} checks, {failed} not matching.")
    if failed:
        raise SystemExit(1)


if __name__ == "__main__":
    main()
