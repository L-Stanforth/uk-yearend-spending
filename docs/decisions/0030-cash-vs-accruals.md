# 0030. Cash vs accruals (K07, K08, K28, K30): the cash scope, the coverage band and the date basis

Date: 28/12/2026. Status: accepted, **amended by [ADR 0034](0034-known-gaps-in-the-spend-files.md)** (known gaps count as missing months, and the Home Office's grants stop in December 2018, not April 2019). Amends doc 03's K07, K08 and K28 (the cash scope and the gate) and its "all-recipient cash spend" definition. Builds on [ADR 0028](0028-spend-lines-in-silver.md) (the matched scope), [ADR 0029](0029-recipient-sector.md) (recipient sector) and [ADR 0009](0009-provision-utilisation.md) (utilisation of provisions). Decided in stage 3, chunk 5. The Consequences use the 01/01/2027 build, with ADR 0034's gaps and the stage 3 review's fixes; the Context keeps what I measured on 28/12/2026.

## Context
Doc 01's hypothesis is that a March rush in accruals is paid for in April, so it should show in April cash. Doc 03 tests that by setting matched £25k cash (K07 March, K08 next April) against the comparable accruals of the same organisations (K30), with K28 (cash over comparable accruals) as a gate at 50%. I measured it on the real data on 28/12/2026, with comparable accruals as the final return's months 1 to 12, RDEL plus CDEL, non-pay and not non-cash (`is_comparable_to_25k`):
- **All-recipient cash isn't comparable.** With every £25k line counted, K28 was 6 to 26 for DHSC, 1.7 to 3.7 for DfT and up to 3.3 for DfE. DHSC's files hold £1.4tn of payments to NHS England and NHS trusts; DfT's hold its grants to Network Rail, National Highways and HS2. OSCAR consolidates a group: a department's grant to a body in its own group drops out, and the body's own spending is recorded instead. The cash side counts the grant; the accruals side counts what the grant bought.
- **A body's own sponsor can't be looked up.** Matching each recipient to its OSCAR group would drop exactly the payments OSCAR drops. But the ONS guide's sponsoring entity column is blank for 2,109 of its 3,382 bodies.
- **DfE's academy grants are the exception.** OSCAR keeps them at DfE core and nets them off through a separate offset organisation (`XXX022`), so they are comparable and should stay in.
- **Coverage fails both ways.** With payments to central government and NHS recipients left out, K28 is 0.6 to 1.5 for MoJ, HMRC, DfT, DWP and most DfE years. MoD is about 0.3 every year. The Home Office drops from 1.1 to 1.3 to about 0.2 in 2019-20: its files stop including police grants to PCCs from April 2019, though the pages and months carry on. Cabinet Office is 6 to 8 in 2024-25 and 2025-26.
- **Most departments don't say what their date column is.** Every file's date header and the text of all 762 £25k pages show only the Home Office stating its basis: since 2020 its pages say payments to other government departments carry the invoice date, and grant lines an accounting date within three days of payment. MoD and HM Treasury head their files "payment date"; most others head them "date".
- **Each matched organisation is in one OSCAR group in every year.** DExEU's lines in Cabinet Office files belong to DEU077.

## Options
For the cash scope:
1. **All recipients**, as doc 03 says. K28 runs to 26, and the comparison would set DHSC's grants against the NHS's own spending.
2. **Leave out cash paid to central government and NHS recipients**, using ADR 0029's recipient sector.
3. **Leave out cash paid to bodies in the payer's own OSCAR group.** The right rule, but the ONS guide can't supply the sponsor for most bodies.

For the gate:
1. **K28 ≥ 50%**, as doc 03 says.
2. **0.5 ≤ K28 ≤ 2.0.**

## Decision
Cash scope option 2, and gate option 2.
- **Cash** (`int_cash_month`): matched £25k lines by payment month, less those paid to central government or NHS recipients, under the OSCAR group of the paying organisation. Payments to local government and schools, other public bodies, the private and third sector and unclassified recipients stay in.
- **Comparable accruals** (`int_comparable_accruals_month`): the final return's months 1 to 12, RDEL and CDEL, `is_comparable_to_25k`, for the organisations with matched lines that FY, in the months the group reported (as `int_oscar_month_outturn` decides them). Utilisation of provisions is kept apart.
- **Gate.** The indices are shown only where 0.5 ≤ K28 ≤ 2.0 and both sides have twelve months. Cash far above accruals is as much a scope mismatch as cash far below. The band rests on coverage alone, and I fixed it before comparing any K07 or K08 with K30. Outside it, `coverage_status` says why: cash below half of accruals, cash above twice accruals, incomplete months or no accruals.
- **Null rules.** K07, K08 and K30 follow K03: null when the month or the run rate is ≤ 0. K08 needs April of the next FY. K28 needs twelve months on both sides.
- **K08's gate is its own year's** (added 01/01/2027). K08 sets one April of cash against the year before's cash run rate, so the next year supplies one month and doesn't have to pass the gate. That April must still have no known gap. Asking the next year to pass as well would drop 17 of the 57 K08s: 8 from 2022-23, because 2023-24 has no OSCAR; 6 from 2025-26, because 2026-27 isn't finished; 2 whose next year has known gaps; and DHSC 2020-21 (1.42), the only one whose next year falls outside the band (K28 0.45). The result would be much the same: a median of 1.25 instead of 1.23, and 29 of 40 above the run rate instead of 42 of 57.
- **Provisions (ADR 0009).** Payments out of provisions are cash, so K28 and K30 are also reported with utilisation added back to the accruals side. The gate stays on the headline K28.
- **Date basis.** The `spend25k_date_basis` seed records each department's basis: *payment* where most files head the column payment date, invoice paid date or date paid (MoD, HM Treasury), *mixed* where the pages say otherwise for some lines (Home Office), and *not stated* for the rest. It's flagged beside K07 and K08.
- **Mart.** `mart_cash_comparison` has one row per OSCAR group and FY, with every numerator and denominator, the gate, the COVID flag, the date basis and the provisions sensitivity. MetricFlow has K07, K08, K28 and K30 as ratio metrics over it (ADR 0020).

## Consequences
- 58 of the 100 department-years with matched cash are comparable (64 before the fixes). Outside the band: MoD (every year), the Home Office from 2019-20, DHSC in 2016-17 to 2019-20 and 2021-22, Cabinet Office in 2024-25 and 2025-26, HM Treasury in 2016-17, 2024-25 and 2025-26, and DfE in 2016-17. Without twelve usable months: DWP in 2017-18 to 2019-20, MoJ in 2017-18, and the Home Office in 2016-17, 2018-19 and 2020-21 (known gaps, ADR 0034), so the Home Office is comparable only in 2017-18. 2023-24 has no OSCAR, so it has no accruals; MoD 2017-18 is missing a month of files; DExEU's two months in 2019-20 are incomplete.
- Across the comparable rows, the accruals March index is higher than the cash March index in 45 of 55, and April cash is above the run rate in 42 of 57. Medians: K07 1.25, K08 1.23, K30 1.49 (without the COVID years 1.19, 1.23 and 1.46). Pooled: K07 1.17, K08 1.31, K30 1.28.
- K08 can't tell paying March's invoices in April from paying the new year's grants up front in April, or from new spending. The highest two, DfT 2019-20 (4.21) and Cabinet Office 2019-20 (4.06), both use April 2020, the first full month of COVID: it has £1.3bn of rail franchise payments at DfT and £136m of clinical goods at Cabinet Office. The COVID flag doesn't catch them, because it marks the financial year, not the next April. The finding has to say so.
- I approved this result for the finding on 01/01/2027, with the grants and April 2020 caveats. I first approved it on 28/12/2026, on the figures before the fixes (47 of 61, and 46 of 64).
- Small payments between central bodies in different groups (fees to HMRC, legal services from GLD) leave the cash side but stay in accruals. They are a small share of comparable spend, but they pull K28 down a little.
- I recomputed MoJ and DfT for every year in plain Python from silver and the seeds, and all 20 department-years matched the mart.
- The three new models take under a second of the real `dbt build` (75 s in all), and peak memory stays at 7.7 GB.
