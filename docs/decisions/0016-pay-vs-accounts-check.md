# 0016. How K35 compares OSCAR pay with the annual accounts

Date: 26/12/2026. Status: accepted. Amends [ADR 0006](0006-spike-test-pay-control-and-scope.md) (K35: which departments are expected to differ). Decided in stage 1, chunk 7.

## Context
K35 checks the pay slice used by the spike test: OSCAR group RDEL staff costs (final, annual) ÷ staff costs in the departmental group's annual report and accounts, for the 10 named departments in 2018-19 and 2023-24, within ±10%. ADR 0006 and doc 03 said DHSC and DfE were expected to differ (NHS trusts, academies) and should be listed, not tested. Building it raised four questions:

1. **Which line of the accounts.** Staff cost tables end in different places: some after recoveries only, some also after staff costs charged to capital, a few with extra lines (inward secondments, untaken leave).
2. **Which OSCAR source for 2023-24.** 2023-24 has no in-year file (HM Treasury's zip returns 404), so its only outturn is the November 2026 annual file, which is on current boundaries, not 2023-24's own. For 2022-23 the restatement moves a department's pay by −14% to +10%.
3. **DHSC.** Its staff cost tables are images. Read from the rendered pages, DHSC's group totals are £58,313.9m (2018-19) and £89,949.0m (2023-24), against OSCAR RDEL pay of £58,071.5m and £89,560.8m: ratios of 0.996 in both years. The 2018-19 accounts put NHS providers inside the group.
4. **DfT 2018-19.** OSCAR RDEL pay is 0.284 of the accounts. Network Rail's pay (£1,540.7m) sat in AME before Control Period 6; RDEL plus AME pay is 0.904.

## Decision
1. **The accounts' figure is the bottom line of the group's audited staff costs table, current-year column, as printed,** with what it includes recorded in the seed (`pay_accounts_check`, with PDF and printed page). Netting every figure of capitalised staff costs would move four departments by 1–3% and needs judgement per report; the ±10% tolerance absorbs it.
2. **OSCAR's side** is RDEL pay as doc 03 defines it, under the ADR 0005 status rule: from the final return (R13, months 1–12 plus Period 0) where one exists, otherwise from the annual file. 2023-24 therefore compares on current boundaries; the mart says which source each row uses.
3. **Expected differences are measured, not assumed.** DHSC is tested like any other department. DfE stays listed (academy trusts are outside its accounts but inside OSCAR's group: ratios of 32 and 36). DfT 2018-19 is listed with the Network Rail reason. Each reason sits in the seed's `expected_difference` column.

## Consequences
- **K35 passes for 13 of the 16 tested department-years,** and 4 warn: HM Treasury in both years (0.795, 0.816; the accounts' group includes bodies such as UKAR and the Royal Household whose pay isn't in OSCAR's HMT pay), Cabinet Office 2023-24 (0.787, probably the current-boundaries restatement) and MoJ 2018-19 (1.133, unexplained). They go on the data quality page.
- The DHSC check supports the spike test's pay slice for its largest department, which matters because DHSC and DfE are 78% of the pooled non-pay base (ADR 0013). The "DHSC and DfE" robustness variant stays: it tests concentration, not the pay definition.
- The two DHSC figures were read from page images, not a text layer; the seed says so, so they can be checked by eye.
