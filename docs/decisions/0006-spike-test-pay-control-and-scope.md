# 0006. Spike test: pay control, decision gate and scope

Date: 21/12/2026. Status: accepted, **K35's expected differences amended by [ADR 0016](0016-pay-vs-accounts-check.md)** (DHSC is tested; DfE and DfT 2018-19 are listed). Amends [ADR 0005](0005-design-corrections-from-phase-1-review.md) rule 3 and [ADR 0002](0002-headline-question-sources-and-scope.md) scope. Builds on the office-hours design doc and the Phase 1 engineering re-review (both 21/12/2026). **Correction 22/12/2026 (context 5 and rule 3.4):** measured on 2021-22, the in-year files don't fold year-end adjustments into the months; they have no Period 0 at all. Final-return March is therefore comparable across eras. The gate, which uses R12, is unaffected either way. **§1 and §4 amended by [ADR 0012](0012-non-pay-index-floor.md):** the non-pay index gets the same floor as the pay index, and the outcome is also reported without DfT 2019-20. **Build note 22/12/2026:** the arrears override (§3 rule 2) is an `is_arrears` flag derived from the data, not a release calendar entry. The gate result is recorded in [ADR 0013](0013-spike-test-gate-result.md).

Once accepted, the thresholds and the gate rule below are fixed. They are written before any stage 1 result exists and are not changed after results are seen. Data checks so far have counted rows and returns only; no March value or index has been computed.

## Context
The accruals March spike is real in the ledger (2025-26 March index 1.6–1.7 for DfT, Home Office, DWP and MoD), but a spike in the books isn't the same as a rush to spend. Year-end accounting (accruals for goods received not invoiced, provisions, pay awards) also lands in March. Stage 1 has to tell the two apart before the build gets broad, and the rule for doing that has to be committed first, so the data can't shape the test.

The office-hours design proposed a decision gate with fixed thresholds. The engineering review's outside voice found two problems with it:
- **O1:** it couldn't return "Bookkeeping" in the very case it was built for. If year-end accounting lifts pay and non-pay March equally (both 1.40), the gap is 0.00 but non-pay is above 1.05, so the old rule said "Mixed".
- **O2:** it had no noise model. Revisions alone moved MoD's March index by 0.30 (review V6), so a fixed 0.15 threshold could pass or fail on noise.

Counts-only checks on 21/12/2026 (2019-20 OSCAR I extract; 2021-22 in-year returns; HM Treasury's period-version workbook) established what the test can use:
1. **Pay is coded in both eras.** `PESA_ECONOMIC_GROUP_CODE = STAFF COSTS`: 417,093 RDEL rows in 2019-20, mostly ESA-D1 (wages and salaries), some ESA-P2 (bought-in staff). Same field in the in-year files.
2. **Every month has a return.** OSCAR I 2019-20 holds R0–R13, each covering April–March. HM Treasury's workbook: return Rn holds actuals for months 1–n, so **R12 (filed in April) is the first return with March as an actual** and R13 (May) is final. Some departments report one or two months in arrears.
3. **NHS trusts and academies don't appear as organisations with staff-cost rows.** DHSC shows pay for 18 bodies (NHS England, CQC, NICE…) and DfE for 10. Their pay control may cover only part of the group.
4. **A Locked final return holds full data.** In the 2021-22 final return (R13), HMRC, Home Office and Cabinet Office are entirely `Locked`, with the same number of non-zero rows as in R12 (Home Office 9,998). ADR 0005 rule 3 would null them.
5. **The eras treat year-end adjustments differently.** OSCAR I keeps them in R13 `Period 0`; the in-year files fold them into months P01–P12.
6. **Scope:** 47 departmental groups carry a Budget Exchange group in 2019-20 (5 BX1, 10 BX2, 32 BX3), plus 3 devolved administrations with none.

## Options considered
- **A. Keep the office-hours gate** (fixed thresholds 0.15 and 1.10). Rejected: one outcome is unreachable, and the thresholds aren't grounded in the data's own noise.
- **B. Gate on pay-adjusted excess with a placebo-month noise model** (chosen). Bookkeeping becomes reachable; each department is judged against its own ordinary months.
- **C. Drop the gate and report the indices descriptively.** Rejected: it lets the headline be chosen after the results are seen.

## Decision

### 1. Pay and non-pay slices
- **Slice:** the RDEL part of controllable spend (the K01–K06 basis: depreciation, impairments and provisions excluded; unclassified DEL income rows counted in RDEL). CDEL holds almost no pay and is left out. Capitalised staff costs (ESA-P51) sit in CDEL, so they're outside the slice; a build test checks there are none in RDEL.
- **Pay** = rows with `PESA_ECONOMIC_GROUP_CODE = STAFF COSTS`, all ESA codes, using HM Treasury's own classification. Sensitivity: pay excluding ESA-P2 (bought-in staff), reported next to the headline.
- **Non-pay** = the RDEL slice minus pay. Income rows stay in, with their negative sign.
- A department-year's **pay index is null** when its pay run rate is ≤ 0 or below the larger of £2m a month and 5% of its RDEL run rate.

### 2. New metrics (to be added to doc 03)

| ID | Name | Definition | Grain |
|---|---|---|---|
| K31 | Pay March index | K03 on the pay slice: `S_pay(12) / R_pay` | Dept × FY |
| K31b | Pay March index, first-reported | K03b on the pay slice | Dept × FY |
| K32 | Non-pay March index | K03 on the non-pay slice | Dept × FY |
| K32b | Non-pay March index, first-reported | K03b on the non-pay slice | Dept × FY |
| K33 | Non-pay-specific March excess | `K32 − K31`, in index points. Null if either is null | Dept × FY |
| K33b | Non-pay-specific March excess, first-reported | `K32b − K31b` | Dept × FY |
| K34 | Placebo rank | How many of the department's 11 placebo months its pooled first-reported excess beats (section 4) | Dept (pooled over gate years) |
| K35 | Pay vs accounts | OSCAR group RDEL staff costs (final, annual) ÷ staff costs in the departmental group's annual report and accounts. Data quality, severity warn, tolerance ±10% | Dept × FY (seeded years) |
| K36 | Spike test outcome | Bookkeeping, Non-pay-specific March excess, or Mixed (section 4) | One result per variant |
| K37 | Period 0 share | OSCAR I R13 `Period 0` amount ÷ (Σ R13 months 1–12 + Period 0), RDEL slice. OSCAR I years only | Dept × FY |

K06 (year-end revision share) is also split by pay and non-pay. K31–K33 and the K06 split live on `mart_phasing` through its `cost_type` column (all, pay, non-pay), as agreed in the engineering review. K34 and K36 need a new grain (pooled per department, and one row per test variant), so they get a new mart, `mart_spike_test`.

### 3. Rules the checks made necessary
1. **First-reported March comes from R12** (the first return with March as an actual), per the release calendar seed.
2. **Arrears departments.** A department-year counts as in arrears when its March value in R12 equals its March value in R11 (RDEL slice total, within £0.1m). That's an unchanged forecast, so March isn't yet an actual. It's an equality test that reveals no magnitude. For such department-years the release calendar records an arrears override, the first-reported variants (K03b, K31b–K33b, K06) are null, and the department-year leaves the gate population. They're listed on the data quality page.
3. **ADR 0005 rule 3 is scoped to in-year returns.** "Missing, zero or entirely Locked → null" applies to returns R0–R12. An entirely Locked **final** return (R13) is valid: it means the year is closed. This amends ADR 0005 rule 3.
4. **Period 0.** OSCAR I monthly series use the R13 months only, as K01 already says. R13 `Period 0` is reported separately as K37 and included in annual totals (K24). The final-return variants therefore differ by era: OSCAR I keeps year-end adjustments out of March, while the in-year files fold them into the months. The dashboard marks this era break. **The gate uses first-reported values from R12, which contain no year-end adjustments in either era, so it isn't affected.**

### 4. The spike test (decision gate)

**Population.** The 10 named departments. Non-COVID years with a usable first-reported March: 2016-17 to 2019-20 (OSCAR I) and 2022-23 to 2025-26 (in-year files), minus arrears department-years and department-years with a null pay index. A department has a valid result when it keeps at least 3 such years.

**Pooling.** Ratios of summed numerators and denominators (ADR 0004), never averages of ratios. For each department, across its valid years:
- `NP0 = Σ S₀,np(12) / Σ R₀,np` and `P0 = Σ S₀,pay(12) / Σ R₀,pay`; pooled first-reported excess `X0 = NP0 − P0`.
- **Placebo months:** for each month m in 1–11, the same calculation with month m in place of March, against the mean of the other ten months among 1–11 (March left out of every baseline). All values come from the same R12 return. This gives 11 placebo excesses `X_m`.
- **Pass:** the department passes when its March excess `X0 > 0` and beats at least 10 of its 11 placebo excesses (K34 ≥ 10). That is the 90th-percentile rule made exact for 11 values.

The same pooling across all valid departments gives the **pooled excess** `X0_all`.

**Outcome (K36), evaluated in order; the first match wins:**
1. **Bookkeeping:** `X0_all < 0.05`. Reading: the March spike is common to pay and non-pay, so it's mostly year-end accounting.
2. **Non-pay-specific March excess:** at least 8 departments have a valid result, and at least 6 of them pass.
3. **Mixed:** everything else, including fewer than 8 valid departments (reported as "insufficient data").

**Robustness, reported with the result:**
- The outcome is recomputed without DHSC and DfE (their pay may exclude NHS trusts and academies). If it changes, the finding says the result isn't robust and shows both.
- The final-return variant (K33) is shown alongside.
- The pay-excluding-ESA-P2 sensitivity is shown alongside.

**Wording rule for "behaviour".** A non-pay-specific excess can still be year-end accruals that pay doesn't have. The written finding may call it behaviour ("spend it or lose it") only if, in plan years 2016-17 to 2019-20, department-years forecasting an underspend above their carry-forward limit at the December return (K17 at `r_SE` > K12) show a pooled first-reported excess at least **0.10** higher than those at or below it, with at least 8 department-years in each group. Otherwise it's described as "a non-pay-specific March excess, not linked to the carry-forward position". K18 isn't used here, because it's partly linked to the March index by construction. COVID years (2020-21, 2021-22) are shown as a sensitivity only.

**Outcomes for the project:**
- *Bookkeeping:* the headline becomes "the March spike is mostly year-end accounting". Stage 2 still runs; K18 is read as forecasting of year-end adjustments.
- *Non-pay-specific March excess:* the headline stays, with the wording rule above. Stage 2 as planned.
- *Mixed:* the headline names which departments pass. Stage 2 unchanged.
- In every case I approve the result before stage 2 starts.

**Fallback.** If no OSCAR I year has a usable R12, the gate runs on 2022-23 to 2025-26 only. The finding then says it rests on post-COVID, high-inflation years. In those years, one-off pay awards accrued at year end raise the pay index, which pushes the result towards Bookkeeping.

### 5. Scope: all included groups for accruals questions 1–3
- **Included:** departmental groups with a `BX_VALIDATION_GROUP` (OSCAR I years), and for OSCAR II years, where the field is blank, a seed `included_groups` carried forward by group code with machinery-of-government changes noted. In 2019-20 that's 39 groups.
- **Excluded, with the reason stored in the seed:**
  - devolved administrations (Northern Ireland Executive, Scottish Government, Welsh Government): different carry-forward rules, and out of scope in the brief;
  - parliamentary bodies whose budgets Parliament sets rather than HM Treasury (2019-20: House of Commons Administration, House of Commons Members, House of Lords, IPSA, National Audit Office, Electoral Commission, Local Government Boundary Commission for England, Parliamentary and Health Service Ombudsman).
- Fee-funded regulators stay in; the existing null rules drop them where their run rate is ≤ 0.
- Question 4 (£25k) stays at the 10 named departments. The dashboard defaults to the 10; all included groups are selectable.

### 6. COVID regime
FY 2020-21 and 2021-22 are flagged as a COVID regime. Headline averages are shown with and without them, and they're outside the gate population.

### 7. Tests
- **T4:** dbt unit test of K36 on hand-built fixtures for each outcome, the evaluation order, and the insufficient-data case.
- **T7:** dbt unit test of the placebo calculation (baselines leave March and month m out; K34 counts correctly).
- **Data tests:** no ESA-P51 rows in the RDEL slice; every account code has a pay or non-pay flag (T3); arrears overrides agree with the R11/R12 equality check; an entirely Locked R13 department keeps its values (rule 3 scoping).
- **K35 (warn):** pay vs accounts for 10 departments in two seeded years, 2018-19 and 2023-24. DHSC and DfE are expected to differ and are listed, not failed.

## Consequences
- The headline is now testable both ways. The project can honestly conclude "mostly accounting", and the write-up says so in advance.
- Stage 1 adds about 12 metric columns (`cost_type` on `mart_phasing`), one new mart (`mart_spike_test`), two seeds (`included_groups`, `pay_accounts_check`), and the arrears override logic in the release calendar.
- `dim_department` becomes one row per departmental group, with `is_named_10` and `is_included` flags and the exclusion reason.
- ADR 0005 rule 3 now applies to in-year returns only.
- Docs 02–05 need updating to match (stakeholder brief: devolved administrations stay out, and "the UK has never measured this properly" becomes "I found no published UK measurement"; KPI definitions: K31–K37 and rules 3.1–3.4; data model: the marts, seeds and flags above; wireframes: pay control and first-reported views on page 2, gate result on page 6). That's a separate change.
- Numbers committed on acceptance (21/12/2026), not to be changed after results: Bookkeeping cut-off 0.05; 10 of 11 placebo months; at least 6 of at least 8 valid departments; at least 3 valid years per department; behaviour wording gap 0.10 with at least 8 department-years per group; pay null floor max(£2m/month, 5% of RDEL run rate); arrears equality within £0.1m; K35 tolerance ±10%.
