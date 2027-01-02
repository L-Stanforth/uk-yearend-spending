# KPI definitions

Phase 1 (design), chunk 3. Drafted 21/12/2026. **Revised 21/12/2026 after the [Phase 1 review](../reviews/phase-1-design-review.md)** (see [ADR 0005](../decisions/0005-design-corrections-from-phase-1-review.md)). **Revised again 21/12/2026 for [ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md)** (spike test, pay control, all-groups scope). Builds on [ADR 0002](../decisions/0002-headline-question-sources-and-scope.md), [ADR 0003](../decisions/0003-kpi-method-choices.md) and the [stakeholder brief](02-stakeholder-brief.md).

This file is the **single source of truth for every metric**. The dbt models, the Evidence pages and the MetricFlow metrics ([ADR 0014](../decisions/0014-metricflow-semantic-layer.md)) all implement these definitions, and tests check they agree. Each metric has an ID (`K01`…) for code comments and tests to refer to. Review finding IDs (`V1`…) mark what changed.

## 1. Shared conventions

| Convention | Rule | Why |
|---|---|---|
| Financial year | 1 April – 31 March, labelled `2025-26`. **Fiscal month** 1 = April … 12 = March | UK government year |
| No Period 13 | OSCAR files have months P01–P12 (monthly returns) or P00 (annual). There's no P13 or P14. **Monthly values come from the final return of the year.** "First-reported March" (before year-end revisions) is kept for the sensitivity check (K03b, K06) | V6, ADR 0005 rule 1 |
| Units | Stored in **pounds** (OSCAR's £ thousands × 1,000 at ingestion). Shown in £m to 1 decimal place | One unit in the model |
| Prices | **Nominal** (cash) | The headline metrics are ratios within a year, so inflation cancels out |
| Sign | Spending is positive. Credits and income are negative and stay in | Matches both sources |
| OSCAR status | **Confirmed or Locked, case-insensitive.** Submitted or Draft only where no Confirmed or Locked row exists for the same key | V5. Whole departments are Locked in some returns |
| Missing returns | A department that is missing, all-zero or entirely unusable (incl. entirely Locked) in an **in-year return (R0–R12)** gets **null** metrics for that return, never 0. An entirely Locked **final return (R13)** is valid: the year is closed | V4. Otherwise forecast error is −100%. Scoped by [ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md) (2021-22 R13 is entirely Locked for HMRC, Home Office and Cabinet Office, with full data) |
| First-reported March | Comes from **R12**, the first return with March as an actual (HM Treasury's period-version workbook: return Rn holds actuals for months 1–n). A department-year whose R12 March equals its R11 March (RDEL slice, within £0.1m) is **in arrears**: first-reported metrics are null and it's listed | [ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md) rules 3.1–3.2 |
| Period 0 (OSCAR I) | OSCAR I R13 holds year-end adjustments in `Period 0`. Monthly series use months 1–12 only; Period 0 is reported as K37 and included in annual totals (K24). The in-year files have no Period 0: measured on 2021-22, the in-year R13 months equal OSCAR I's R13 months 1–12, and OSCAR I's Period 0 has no in-year counterpart. So final-return March figures are comparable across eras, and from 2022-23 Period 0 (K37) and complete annual totals need the OSCAR II annual Outturn files (`P00`). First-reported figures (R12) are unaffected | [ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md) rule 3.4 |
| COVID regime | FY 2020-21 and 2021-22 are flagged. Headline averages are shown with and without them | [ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md) |
| Basis | Every metric is either **accruals** (OSCAR) or **cash** (£25k). Every chart says which | The finding depends on the difference |

### Two scopes (V2, V3)

| Scope | Definition | Used for |
|---|---|---|
| **Group** | The whole departmental group, all OSCAR organisations including ALBs (NHS trusts, Network Rail, academies…), identified by `DEPARTMENT_GROUP_CODE`. Accruals questions 1–3 cover every **included group** (below); the dashboard defaults to the 10 named departments | Q1 headline phasing (accruals), Q2, Q3, K24. This is the level control totals and the carry-forward incentive apply to |
| **Matched** | OSCAR organisations whose payments appear in the department's £25k files, mapped through `map_source_org` | Cash vs accruals comparison only (K07, K08, K28, K30) |

**Included groups (accruals Q1–3, [ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md)).** Departmental groups with a `BX_VALIDATION_GROUP` (OSCAR I years), carried forward by group code in the `included_groups` seed for OSCAR II years, where the field is blank. Excluded, with the reason stored: devolved administrations (different carry-forward rules) and parliamentary bodies whose budgets Parliament sets (House of Commons Administration and Members, House of Lords, IPSA, NAO, Electoral Commission, Local Government Boundary Commission for England, Parliamentary and Health Service Ombudsman, and from 2020-21 Parliament: Restoration and Renewal). A recycled code keeps its band: DEC066 (DECC, then DESNZ from 2024-25) carries DECC's BX2, BIS084 (BEIS, then DSIT) BX1 and UKT013 (DIT, then DBT) BX3. 39 groups in 2019-20; 38–40 a year across the loaded years, 2016-17 to 2025-26. Question 4 (£25k) stays at the 10 named departments.

### Spend definitions

| Name | Definition | Used for |
|---|---|---|
| **Controllable spend** (accruals, group) | OSCAR DEL (resource and capital), **excluding depreciation, impairments and provisions, and disposals, write-offs and notional items** by economic group ([ADR 0008](../decisions/0008-non-cash-exclusions.md)), **and payments out of provisions** (the "utilisation of provisions" accounts, [ADR 0009](../decisions/0009-provision-utilisation.md)). **Including** DEL income rows coded neither resource nor capital, which are counted in RDEL as control totals count them (V7). Affected department-years are flagged | K01–K06, K14–K18 |
| **Control total** (accruals, group) | OSCAR Plans or Outturn for RDEL excluding depreciation and CDEL, as defined in that year | K09–K13 |
| **Pay** (accruals, group) | The RDEL part of controllable spend with `PESA_ECONOMIC_GROUP_CODE = STAFF COSTS`, all ESA codes. Sensitivity: excluding ESA-P2 (bought-in staff). Capitalised staff costs (ESA-P51) sit in CDEL, outside the slice | K31, K33, K06 split ([ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md)) |
| **Non-pay** (accruals, group) | The RDEL part of controllable spend minus pay. Income rows stay in with their sign | K32, K33, K06 split |
| **Comparable accruals** (accruals, matched) | Controllable spend restricted to **non-pay economic categories** (procurement, grants, capital) for matched organisations, from the final return. Utilisation of provisions stays out but is reported added back as a sensitivity ([ADR 0030](../decisions/0030-cash-vs-accruals.md)) | K28, K30 |
| **Recipient sector** (cash) | Each £25k line is classified by who received it: central government · local government and schools · NHS · other public sector · **private and third sector** · unclassified (V8) | K07, K08, K19–K22 |
| **Private-sector cash spend** | £25k lines whose recipient sector is private and third sector | K20–K22 (what gets bought) |
| **Matched cash spend** | £25k lines for matched organisations, less those paid to central government or NHS recipients, which OSCAR records as the recipient's own spending ([ADR 0030](../decisions/0030-cash-vs-accruals.md)) | K07, K08, K28 (timing comparison against comparable accruals) |

Why the exclusions: AME is demand-led with no use-it-or-lose-it limit. Non-cash entries (depreciation, impairments, provisions, disposals, write-offs, notional items) land at year end without any purchasing. Pay is in DEL but excluded from the £25k files by rule, so the cash vs accruals comparison must drop it from both sides.

### Years per metric (ADR 0005)

| Metrics | Years |
|---|---|
| K01–K08, K19–K22, K28, K30 | FY 2016-17 – 2025-26 |
| K31–K33, K37 | FY 2016-17 – 2025-26 (K37 OSCAR I years only, to 2021-22); first-reported variants only where R12 is usable |
| K34, K36 | Gate years: 2016-17 – 2019-20 and 2022-23 – 2025-26, minus arrears department-years |
| K35 | Seeded years 2018-19 and 2023-24 |
| K09–K13, K17 | **FY 2016-17 – 2021-22** (OSCAR I Plans). 2022-23 – 2025-26 only if a final-plans seed is built |
| K14–K16, K18, K29 | Every year with forecast returns (confirmed per year in the build) |

## 2. Metric catalogue

| ID | Metric | Q | Basis / scope | Grain |
|---|---|---|---|---|
| K01 | Monthly controllable spend | 1 | Accruals · group | Dept × control budget × FY × fiscal month |
| K02 | Run rate (Apr–Feb) | 1 | Accruals · group | Dept × control budget × FY |
| K03 | **March index** | 1 | Accruals · group | Dept × control budget × FY |
| K03b | March index, first-reported March | 1 | Accruals · group | Dept × control budget × FY |
| K04 | March excess | 1 | Accruals · group | Dept × control budget × FY |
| K05 | March share | 1 | Accruals · group | Dept × control budget × FY |
| K06 | March year-end revision share | 1 | Accruals · group | Dept × control budget × FY |
| K07 | Cash March index | 1 | Cash · matched | Dept × FY |
| K08 | Cash April index | 1 | Cash · matched | Dept × FY |
| K09 | Final plan | 2 | Accruals · group | Dept × control total × FY |
| K10 | Outturn | 2 | Accruals · group | Dept × control total × FY |
| K11 | **Underspend** (£ and %) | 2 | Accruals · group | Dept × control total × FY |
| K12 | Carry-forward limit | 2 | Accruals · group | Dept × control total × FY |
| K13 | Carry-forward taken vs limit | 2 | Accruals · group | Dept × control total × FY |
| K14 | Forecast full-year spend | 3 | Accruals · group | Dept × control budget × FY × return |
| K15 | **Forecast error** (and absolute error) | 3 | Accruals · group | Dept × control budget × FY × return |
| K16 | Forecast bias and MAPE by horizon | 3 | Accruals · group | Dept × horizon (across FYs) |
| K17 | Forecast underspend vs plan | 3 | Accruals · group | Dept × control total × FY × return |
| K18 | **Late spend-up** | 3 | Accruals · group | Dept × control budget × FY |
| K19 | Recipient sector | 4 | Cash | £25k line |
| K20 | March index by expense category | 4 | Cash · private sector | Dept × category × FY |
| K21 | **Supplier concentration (HHI)**, March vs other months | 4 | Cash · private sector | Dept (and all) × FY |
| K22 | Large payment count (≥ £1m) | 4 | Cash · private sector | Dept × category × FY, March and April–February |
| K28 | Cash coverage | 1 | Cash vs accruals · matched | Dept × FY (and month) |
| K29 | Revision to reported actuals | 3 | Accruals · group | Dept × FY × fiscal month |
| K30 | Comparable accruals March index | 1 | Accruals · matched | Dept × FY |
| K31 | Pay March index | 1 | Accruals · group · pay | Dept × FY |
| K31b | Pay March index, first-reported | 1 | Accruals · group · pay | Dept × FY |
| K32 | Non-pay March index | 1 | Accruals · group · non-pay | Dept × FY |
| K32b | Non-pay March index, first-reported | 1 | Accruals · group · non-pay | Dept × FY |
| K33 | Non-pay-specific March excess | 1 | Accruals · group | Dept × FY |
| K33b | Non-pay-specific March excess, first-reported | 1 | Accruals · group | Dept × FY |
| K34 | Placebo rank | 1 | Accruals · group | Dept (pooled over gate years) |
| K36 | **Spike test outcome** | 1 | Accruals · group | One row per test variant |
| K37 | Period 0 share | 1 | Accruals · group | Dept × FY (OSCAR I years) |

K23–K27 and K35 (data quality) are in section 4. **Bold** marks the headline KPI for each question.

## 3. Definitions

### Q1: Phasing

**K01 Monthly controllable spend.** `S(d, b, y, m)` = controllable spend for department *d*, control budget *b* (RDEL / CDEL), year *y*, fiscal month *m* in 1–12, taken from the **final forecast return** of year *y* (or OSCAR I monthly R13 outturn for its years).
- *Cross-check:* for 2021-22, OSCAR I R13 months must match the final forecast return's months per department group × control budget × month, within the ADR 0003 C4 tolerance (±1% or £50m). Measured: 87 of 1,042 cells differ, the largest by £14,932 (Cabinet Office and MoJ). This is a dbt test.

**K02 Run rate.** `R` = mean of `S` over months 1–11. Null if any month is missing. The median is kept as a robustness check (ADR 0003 C2).

**K03 March index.** `MI = S(12) / R`. Null when R ≤ 0 or **S(12) ≤ 0**, labelled "n/a: net credit in March" (V10).

**K03b March index, first-reported March.** `S₀(12) / R₀`, where `S₀` and `R₀` come from the **first return in which March is outturn**, R12 per the release calendar, before year-end revisions. Null for arrears department-years. This replaces ADR 0003's "P13 added to March" sensitivity (V6).

**K04 March excess.** `S(12) − R`, in £.

**K05 March share.** `S(12) / Σ S(1–12)`. The benchmark is 8.3%.

**K06 March year-end revision share.** `(S(12) − S₀(12)) / |S(12)|`. How much of the final March figure arrived as year-end revision after March was first reported. Positive means revisions added to March. Reported next to K03 and K03b, so a reader can see when revisions drive the March index. The review found MoD's index moved from 1.42 to 1.72 from revisions alone.

**K07 Cash March index.** Matched cash spend, by payment date: March ÷ mean of April–February, same FY. Same null rules as K03, and shown only where K28 passes the gate.

**K08 Cash April index.** April payments of FY *y+1* ÷ the April–February run rate of FY *y*, same scope, and shown only where FY *y* passes the gate. FY *y+1* supplies one month and doesn't have to pass ([ADR 0030](../decisions/0030-cash-vs-accruals.md)). A rush paid for after year end shows up here, but so do the new year's grants paid up front in April, so K08 alone can't tell them apart.

**K30 Comparable accruals March index.** K03 computed on **comparable accruals** (matched organisations, non-pay categories). The fair counterpart to K07 and K08, under the same gate.

**K28 Cash coverage.** Matched cash spend ÷ comparable accruals, for the year and for March, with twelve months on both sides.
- **Gate** ([ADR 0030](../decisions/0030-cash-vs-accruals.md)): the cash vs accruals comparison (K07, K08 vs K30) is shown only when **0.5 ≤ K28 ≤ 2.0**. Otherwise it's labelled "not comparable: £25k covers X% of comparable spend" or "not comparable: cash is X× comparable spend". Cash far above accruals is as much a scope mismatch as cash far below. That keeps the dashboard from reading a coverage gap as payment timing (V3).
- *Date basis:* each department's basis is in the `spend25k_date_basis` seed (payment, mixed or not stated) and flagged on K07 and K08. Only the Home Office's pages say some lines carry an invoice or accounting date.

### Q1b: Behaviour or bookkeeping (the spike test, [ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md))

Pay can't be rushed, so pay works as a control: year-end accounting that lifts pay and non-pay March alike leaves no gap between them. All four indices use the RDEL slice, so K31 and K32 don't add up to K03 (which also covers CDEL).

**K31 / K31b Pay March index.** K03 / K03b on the pay slice. **Null** when the pay run rate is ≤ 0 or below the larger of £2m a month and 5% of the department's RDEL run rate.

**K32 / K32b Non-pay March index.** K03 / K03b on the non-pay slice. **Null** on the same rule as the pay index: non-pay run rate ≤ 0 or below the larger of £2m a month and 5% of the department's RDEL run rate ([ADR 0012](../decisions/0012-non-pay-index-floor.md)). Non-pay is net of income, so its base can be small or negative.

**K33 / K33b Non-pay-specific March excess.** `K32 − K31` (final return) and `K32b − K31b` (first-reported), in index points. Null if either side is null. A positive value is spending that rose in March beyond what pay shows. That could be behaviour, or year-end accruals pay doesn't have; the wording rule under K36 decides how it's described.

**K06 split.** K06 computed separately on the pay and non-pay slices, so a reader can see whether the non-pay March excess arrived as year-end revisions.

**K34 Placebo rank.** For each department, pooled over its gate years with ratios of sums: the first-reported excess for March, and for each month m in 1–11 the same calculation with month m in place of March, against the mean of the other ten months among 1–11. All values come from R12. K34 = how many of the 11 placebo excesses the March excess beats. The department **passes** when its March excess is > 0 and K34 ≥ 10.

**K36 Spike test outcome.** Population: the 10 named departments, gate years, at least 3 valid years each. Evaluated in order, first match wins:
1. **Bookkeeping:** pooled first-reported excess across valid departments < 0.05.
2. **Non-pay-specific March excess:** at least 8 departments valid and at least 6 pass.
3. **Mixed:** everything else (fewer than 8 valid departments is reported as "insufficient data").

Reported with: the outcome without DHSC and DfE (their pay may not include NHS trusts and academies), the outcome without DfT 2019-20 (Network Rail's first year in the slice, [ADR 0012](../decisions/0012-non-pay-index-floor.md)), the final-return variant, the sensitivity with utilisation of provisions kept in ([ADR 0009](../decisions/0009-provision-utilisation.md)), the pay-excluding-ESA-P2 sensitivity, and the sensitivity with DEL income rows coded neither resource nor capital taken out of non-pay, as published outturn leaves them out ([ADR 0015](../decisions/0015-reconciliation-rules.md)). **Wording rule:** the finding may call the excess *behaviour* only if, in plan years 2016-17 – 2019-20, department-years with K17 at `r_SE` above K12 show a pooled first-reported excess at least 0.10 higher than those at or below it, with at least 8 department-years in each group. The thresholds are fixed by [ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md) and don't change after results. Department-years are the spike test's gate department-years (headline variant); one whose plan missed its benchmark or whose December return is null has no K17-vs-K12 comparison and is left out. The excess on each side is pooled as the spike test pools it ([ADR 0025](../decisions/0025-late-spend-up-revisions-and-wording-rule.md)).

**K37 Period 0 share.** OSCAR I R13 `Period 0` ÷ (Σ R13 months 1–12 + Period 0), RDEL slice. Shows how much year-end adjustment OSCAR I keeps out of March.

### Q2: Budget vs actual (FY 2016-17 – 2021-22, plus any seeded years)

**K09 Final plan.** OSCAR I Version = `PLANS`, status per section 1, control totals RDEL excl. depreciation and CDEL, as at **Supplementary Estimates** (the latest effective date on or before the Supplementary Estimates publication date for that year, from the `supplementary_estimates` seed). **Includes** the `TYPE_BUDEX` records, which reduce the plan by the carry-forward taken. For seeded years (if built), the value comes from the cited plans seed. **Benchmark** ([ADR 0023](../decisions/0023-budget-outturn-benchmark-and-carry-forward.md)): for the named 10, every limit HM Treasury published in that year's Supplementary Estimates (`estimates_limits`: RDEL including depreciation every year, RDEL excluding depreciation from 2020-21, CDEL) is compared with the OSCAR plan on the same measure, within ±1% or £50m. A department-year control total that misses gets null K11–K13 and is listed by `assert_k09_within_estimates_tolerance`. FCO's plans join FCDO (`budget_group_map`) because the selected extract records FCO's outturn under FCDO.

**K10 Outturn.** Version = `R13` from the **same OSCAR I extract** as K09: the year's selected extract ([ADR 0010](../decisions/0010-oscar-i-vintage-per-year.md)), so plan and outturn share the same department boundaries (V7).

**K11 Underspend.** `U = K09 − K10` (£) and `U% = U / K09`. Positive = underspend. This is the underspend **after** any carry-forward taken, because K09 already includes the `TYPE_BUDEX` reduction. `U%` is null where K09 isn't positive.

**K12 Carry-forward limit.** `L = rate × K09`. The rate comes from the department's **HM Treasury Budget Exchange group** (`BX_VALIDATION_GROUP` BX1 / BX2 / BX3) where published. The rates per group and year are in the `budget_exchange_rates` seed, from each year's Consolidated Budgeting Guidance (the same in every plan year). Null where K09 isn't positive. For 2025-26: BX1 (Total DEL > £14bn) 0.75% RDEL, 1.5% CDEL; BX2 (£2bn–£14bn) 1%, 2%; BX3 (< £2bn) 2%, 4% (V9).

**K13 Carry-forward taken vs limit.** Three figures per department-year:
- **Carry-forward taken** `BX` = −Σ `TYPE_BUDEX` plan amounts, which nets this year's surrender (dated in the year) against last year's drawn down (dated before 1 April). Both parts are kept: `carry_forward_taken_gbp` (surrendered, positive) and `carry_forward_in_gbp`
- **Underspend before carry-forward** `U_pre = U + surrendered`: what was left unspent before the surrender
- **Use of limit** `BX / L`, on the net amount, because the guidance nets last year's carry-forward off this year's allowance (Consolidated Budgeting Guidance §2.9)

This shows how much of the allowed carry-forward a department used, and how much underspend it had beyond it. Use of limit can be above 1: approval up to the limit is automatic and HM Treasury can agree more (§2.6). Below 0 means more was drawn down than surrendered.

### Q3: Forecast accuracy

**Release calendar (V4).** A seed maps each forecast return (per year and era) to the number of months of outturn it contains, from HM Treasury's guide (the June return holds 2 months of outturn, then one more each month). Arrears department-years are derived from the data (R12 March = R11 March), not seeded. The **horizon** `h(r) = 12 − months of outturn`. `r_SE` is the last return before the Supplementary Estimates deadline: R8, the December return, in every year ([ADR 0021](../decisions/0021-r-se-and-supplementary-estimates-dates.md)). All of it is validated against the data in the build.

**K14 Forecast full-year spend.** `F(r) = Σ` controllable spend over months 1–12 in return *r*. Null under the missing-return rule, and for a forecast return (R0–R11) whose full-year total is more than 10× or under a tenth of both returns it's compared with, with at least £100m among them: a data-entry error, not a forecast ([ADR 0022](../decisions/0022-implausible-forecast-returns.md)). A return with no rows for a control total is tested as zero, and the final return is never compared ([ADR 0037](../decisions/0037-empty-control-totals-and-k29-under-the-implausible-rule.md)).

**K15 Forecast error.** `E(r) = (F(r) − A) / A`, where `A = F(final return)` = Σ final-return months 1–12 (ADR 0003 C3). Negative = under-forecast. Absolute error `|E(r)|`. Measured only where `A` is at least **£100m** ([ADR 0024](../decisions/0024-forecast-accuracy-floor-and-budget-group.md)), so small bodies' ratios don't swamp K16.

**K16 Bias and MAPE by horizon.** Across years (and departments, for the overview) at the same horizon: `Bias(h)` = mean of E, `MAPE(h)` = mean of |E|, both over non-null values only. `n` (department-years) is shown with every point. Included groups only, by control budget; pooled for all included groups and for the named 10.

**K17 Forecast underspend vs plan.** `FU(r) = K09 − F(r)`, on the control-total definition. Plan years only. At the budget group, so FCO's forecasts join FCDO's as its plans do; null where K09 missed its benchmark ([ADR 0024](../decisions/0024-forecast-accuracy-floor-and-budget-group.md)). Compared with K12, it shows whether the expected underspend at `r_SE` was **above the carry-forward limit**, the situation where "spend it or lose it" applies most.

**K18 Late spend-up.** `LS = (F(final) − F(r_SE)) / F(r_SE)`: how much forecast full-year spending rose after the December carry-forward deadline. Positive = the department ended up spending more than it forecast at the deadline. `F(final)` is R13's months 1–12 (K15's `A`); null when `F(r_SE)` is null (ADR 0022) or ≤ 0. On `mart_phasing`'s all rows.
- It needs no Plans, so it covers every forecast year.
- It compares forecast returns only with each other (never annual outturn), so reorganisation restatements can't create false values (V7: DWP's −£4.4bn artefact).
- *Caution, stated on the dashboard:* K18 and K03 are **partly linked by construction**. An unforecast March spike raises both. Their association measures whether the March spike was foreseen, not what causes it.
- With plans (K17): department-years with an expected underspend above the limit at `r_SE` are compared with those below it. The behaviour claim uses K33b for that comparison (K36 wording rule), not K18, because K18 is partly linked to the March index by construction. K18 and K03 by group are shown as context.

**K29 Revision to reported actuals.** For each month and control budget: (final-return value − first-reported outturn value) ÷ |final value|, on controllable spend. The first report is the earliest return whose release-calendar months of outturn include the month; null if that return is nulled (missing, or implausible for that control budget) or the department-year is in arrears ([ADR 0025](../decisions/0025-late-spend-up-revisions-and-wording-rule.md), [ADR 0037](../decisions/0037-empty-control-totals-and-k29-under-the-implausible-rule.md)). How much "actual" figures move after first being reported. Context for forecast error (MoJ's April 2025-26 capital went from £170m in R1 to −£393m in R13).

### Q4: What gets bought in March (private-sector cash spend)

**K19 Recipient sector.** Each £25k supplier is assigned a sector per date range, from the first step that names it ([ADR 0029](../decisions/0029-recipient-sector.md)):
  1. The hand-reviewed seed for each department's top 50 suppliers by value
  2. A placeholder name (blank, "Various", "Redacted") → unclassified
  3. An exact match to the **ONS public sector classification guide** or the **GOV.UK organisations list**. The ONS guide wins, with its dates: a closed body keeps its sector, a reclassified one changes on the date the guide gives. A GOV.UK abbreviation doesn't count for a name with a legal form ([ADR 0038](../decisions/0038-spend-file-review-fixes.md))
  4. A name rule for the classes the ONS guide lists en bloc: NHS bodies → NHS; councils, combined authorities, police and crime commissioners, schools, academies and colleges → local government and schools; universities → private and third sector ([ADR 0036](../decisions/0036-universities-and-colleges.md)). Get Information About Schools was the plan for schools, but its site doesn't allow automated access
  5. The longest public-sector reference name the supplier starts with (two words and ten characters or more)
  6. Published `Supplier type` (DHSC only): government → central government, other public → other public sector, company types → private and third sector
  7. A company-style name → private and third sector. Anything still unmatched → unclassified

  Matching normalises case, punctuation, brackets, leading supplier numbers, trailing cost codes and legal suffixes (`LTD`, `LIMITED`, `PLC`), so "STUDENT LOANS COMPANY LTD" matches "Student Loans Company". Names that five DHSC files cut at 20 characters are restored first ([ADR 0035](../decisions/0035-restoring-cut-supplier-names.md)). A line takes its supplier's sector on the payment date. Public-sector flows are kept and shown separately as transfers. They are never dropped.

**K20 March index by expense category.** K07's index on private-sector cash spend, per category: 18 categories plus *other* and *unmapped*. The reviewed `map_expense_type` seed covers each department's types up to 95% of its value, and `expense_category_rules` drafts the rest ([ADR 0031](../decisions/0031-what-gets-bought-in-march.md)). It needs a complete year of files (K23 = 1), and it's null when March or the run rate is ≤ 0. All the department's private-sector lines count, not just the matched scope. Contribution = category March excess ÷ the department's March excess, null unless that's > 0.

**K21 Supplier concentration (HHI).** `HHI = Σ_s (spend_s / total)² × 10,000` over normalised private-sector suppliers, for March and for each of April to February. **ΔHHI** = March − the mean of the eleven monthly HHIs, null unless every month has one. It's one month against one month, because an HHI over eleven months pooled is lower for that reason alone. The pooled HHI is kept for comparison ([ADR 0031](../decisions/0031-what-gets-bought-in-march.md)). A supplier that nets negative counts as zero, and lines with no supplier name are left out. US 2023 merger-guideline bands (1,000 / 1,800) are context only. Shown with matching coverage (K25).

**K22 Large payment count.** Private-sector lines ≥ £1m in March, against the April to February count ÷ 11.

## 4. Data quality and reconciliation metrics

| ID | Metric | Definition | Target |
|---|---|---|---|
| K23 | £25k coverage | Months with a parsed file ÷ months expected, per department × FY. A month known to be missing payments, or to have the wrong amounts, doesn't count ([ADR 0034](../decisions/0034-known-gaps-in-the-spend-files.md)) | 100%. Gaps listed |
| K24 | Reconciliation | **Latest-release** outturn (RDEL and CDEL as HM Treasury publishes them: Confirmed and Locked rows only, DEL income rows coded neither resource nor capital left out) vs **latest published outturn** (Public Spending Statistics November 2026; PESA 2026 alongside), per PESA department × FY, both on current boundaries (V7, [ADR 0015](../decisions/0015-reconciliation-rules.md)) | ±1% or £50m (ADR 0003 C4). Unexplained breaches listed; explained ones kept with their explanation. MoD is the open investigation |
| K25 | Classification coverage | Share of £25k value with a normalised supplier **and** a recipient sector other than unclassified | ≥ 90% of value |
| K26 | Top-supplier review | Share of each department's top 50 suppliers by value with a reviewed sector | 100% |
| K27 | Parse rejects | Rejected rows ÷ rows read, per file | 0% unexplained |
| — | Status fallback use | OSCAR rows taken from Submitted/Draft because no Confirmed/Locked row existed | Listed, expected rare |
| K35 | Pay vs accounts | OSCAR group RDEL staff costs (final, annual) ÷ staff costs in the departmental group's annual report and accounts, seeded for 2018-19 and 2023-24 (the bottom line of the group's audited staff costs table; 2023-24 from the annual file, on current boundaries) | ±10%, severity warn. Department-years with a measured expected difference are listed, not tested: DfE (academies outside its accounts) and DfT 2018-19 (Network Rail's pay in AME). DHSC is tested ([ADR 0016](../decisions/0016-pay-vs-accounts-check.md)) |
| — | Null returns | Department × in-year return combinations nulled by the missing-return rule | Listed |
| — | Implausible returns | Department × forecast return × control total combinations nulled by the implausible-return rule (17 in the November 2026 data; [ADR 0022](../decisions/0022-implausible-forecast-returns.md), [ADR 0037](../decisions/0037-empty-control-totals-and-k29-under-the-implausible-rule.md)) | Listed |
| — | Arrears department-years | Department-years whose March wasn't yet actual in R12 (first-reported metrics null) | Listed |

## 5. Method choices

Accepted in [ADR 0003](../decisions/0003-kpi-method-choices.md): C2 (mean run rate, median as a check), C3 (actual = Σ months 1–12 of the final return), C4 (±1% or £50m). **C1 is superseded by [ADR 0005](../decisions/0005-design-corrections-from-phase-1-review.md) rule 1**, because no Period 13 exists. The spike test, pay control, all-groups scope and the scoping of ADR 0005 rule 3 are in [ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md).

## 6. To verify during the build

- The release calendar: return Rn holds actuals for months 1–n (HM Treasury's period-version workbook, confirmed 21/12/2026). Department arrears are derived per year; `r_SE` is checked per year against the carry-forward records (ADR 0021).
- That OSCAR I extracts for 2016-17 – 2018-19 hold a usable R12 (2019-20 holds R0–R13; 2016-17 was seen with R8–R13).
- Which forecast returns exist each year (OSCAR I from 2016-17; in-year files 2021-22 – 2025-26).
- A published table of final plans for 2022-23 – 2025-26 (Supplementary Estimates or PESA). If none is reliable, Q2 stays at 2016-17 – 2021-22.
- How the Supplementary Estimates date is identified in OSCAR I effective dates (K09).
- The non-cash economic groups ([ADR 0008](../decisions/0008-non-cash-exclusions.md)) in the OSCAR II years. Pay is confirmed as `STAFF COSTS` in 2019-20 (OSCAR I) and 2021-22 (in-year files); check the other years.
- The K35 breaches: HM Treasury (both years), Cabinet Office 2023-24 and MoJ 2018-19 ([ADR 0016](../decisions/0016-pay-vs-accounts-check.md)).
- Each department's £25k date basis.
- The MoD and Scotland 2023-24 and 2025-26 reconciliation gaps (K24). The Home Office gap is explained ([ADR 0015](../decisions/0015-reconciliation-rules.md)).

## Sources
- [Public spending statistics: guidance (July 2026)](https://www.gov.uk/government/statistics/public-spending-statistics-release-july-2026/public-spending-statistics-guidance)
- [Consolidated Budgeting Guidance 2025-26](https://www.gov.uk/government/publications/consolidated-budgeting-guidance-2025-to-2026/consolidated-budgeting-guidance-2025-26)
- [US DOJ: Herfindahl–Hirschman Index](https://www.justice.gov/atr/herfindahl-hirschman-index)
- [Liebman & Mahoney, NBER w19481](https://www.nber.org/papers/w19481)
- [Phase 1 design review](../reviews/phase-1-design-review.md)
