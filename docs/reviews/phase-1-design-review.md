# Phase 1 design review

Date: 21/12/2026. Method: adversarial review. Two independent reviewers tried to break the design by running probes against the real GOV.UK and HM Treasury files. **A finding counts only if it was reproduced by rerunning its command.** Fixes are proposed here. **All 12 were approved and applied on 21/12/2026** ([ADR 0005](../decisions/0005-design-corrections-from-phase-1-review.md)). Where the applied fix differs from the proposal, the note under the table says how.

## Set-up

| | |
|---|---|
| Scope | `docs/design/01`–`05`, ADRs 0001–0004, the project instructions |
| Intent tested | Answer *"Do departments rush to spend before 31 March, and do their own forecasts see it coming?"* for 10 departments, FY 2016-17 to 2025-26. Every KPI computable and correct, the docs consistent, nothing claimed that the data can't support, buildable free on macOS arm64, credible to an FP&A hiring manager |
| Reviewers | Reviewer A and reviewer B, working separately. A third reviewer was planned but produced no output, so the review went ahead with two |
| Data handling | Files were read into memory only. Nothing downloaded was saved to disk |
| Verification | Each finding was rerun by me: the OSCAR downloads re-fetched, the scripts rerun, and the computations re-executed on the reviewers' saved aggregates. Aggregates I re-derived matched the reviewers' byte for byte (MFO R09) |

## Headline

The question is still answerable, and the evidence for it held up: **on an accruals basis March is clearly above the run rate**. In 2025-26, K03 was above 1 for 7 of 10 departments (DfT 1.61, Home Office 1.69, DWP 1.72, MoD 1.72). But the design made assumptions about the OSCAR files that are wrong. Three findings block the design as written, and six change a headline metric.

## Verified findings

Ordered by severity. "Found by" lists the reviewers who found the same root cause independently.

### V1. Budget Plans aren't published after FY 2021-22 (blocks the design)
- **Evidence:** the OSCAR II annual files (Nov 2023 – Nov 2026 releases) have `VERSION_CODE = 'Outturn'` only and `MONTH = 'P00'`. The forecast files have `'Forecast'` only. Plans appear only in the older OSCAR I extracts (to 2021-22). Rerun: 2024-25 annual file, `VERSION_CODE (1): [('Outturn', 39203)]`.
- **Breaks:** K09–K13, K17 and K18 for 2022-23 to 2025-26, including the dashboard's default year. ADR 0002 promises Plans for all 10 years.
- **Found by:** both.

### V2. Scope "core department + agencies" can't be compared with control totals (blocks the design)
- **Evidence:** ALBs' share of DEL excl. depreciation, 2024-25: **DHSC 94%** (NHS trusts £128.8bn), **DfT 68%** (Network Rail £7.3bn), **DfE 43%** (academies £37.1bn). Control totals and published figures are for the whole departmental group.
- **Breaks:** K09–K13 and K24 at core scope. Switching to group scope for everything would break cash vs accruals instead, because the £25k files don't cover NHS trusts, Network Rail or academies.
- **Found by:** reviewer B.

### V3. Cash and accruals measure different spending (changes a metric)
- **Evidence:** Home Office FY 2025-26: the £25k files total £4.2bn against £18.9bn controllable DEL in OSCAR, **22% coverage** (13% in March). Cash March index 0.94 against 1.69 on accruals. Pay is excluded from £25k by rule but included in DEL.
- **Breaks:** the K07/K08 vs K03 comparison. At this coverage, a gap can't be read as payment timing.
- **Found by:** reviewer A.

### V4. Nothing in the forecast files says which months are actuals; missing returns become −100% errors (changes a metric)
- **Evidence:** every return holds P01–P12 with `VERSION_CODE = 'Forecast'`, and the return number is only in the file name. "Actual" months get revised (MoJ April −68% from R01 to R13, DfE +20%). MoD is absent from R01, and MoJ is entirely `Locked` in R09: both give **E = −100%** under K15.
- **Breaks:** the data model's rule (a month is actual once its value stops changing), the horizon in K14, and the K16 funnel and overview tile.
- **Found by:** both.

### V5. The "Status = Confirmed" filter drops whole departments (changes a metric)
- **Evidence:** in the 2021-22 final return, Home Office (£15.3bn), HMRC (£6.4bn) and Cabinet Office (£1.5bn) are entirely `Locked`. MoJ is entirely `Locked` in 2025-26 R09. In the 2025-26 annual file, £209m (2.7%) of DfT RDEL is `Submitted`. OSCAR I writes `CONFIRMED` in capitals.
- **Breaks:** every OSCAR metric for the affected department-years, and K24.
- **Found by:** reviewer A (status values in capitals also by reviewer B).

### V6. No file has a Period 13 or 14 (changes a metric; ADR 0003 C1 can't be built)
- **Evidence:** forecast files have P01–P12, OSCAR II annual files P00, and OSCAR I has Apr–Mar plus "Period 0". Between R11 and R13, revisions land in March for some departments (MoD +£1,196m, DHSC −£405m) and are spread across earlier months for others (DfT £1,496m in P01–P11). MoD's March index moves from 1.42 to 1.72 from these revisions alone.
- **Breaks:** K06, the "add P13 to March" toggle, and ADR 0003 C1's assumption that year-end adjustments sit apart from March.
- **Found by:** both.

### V7. Release vintage, machinery of government changes and income rows distort budget and forecast metrics (changes a metric)
- **Evidence:**
  - **Vintage:** K10 from the first release after year end vs PESA 2026: DfE +5.5% and DWP −33.5% (breaches), but on the November 2026 release both match within 0.1%.
  - **Restatement:** a £4.5bn DfE→DWP restatement is in the first 2025-26 release but not in the forecast returns, so **DWP's late underspend flips from +£202m to −£4,374m**.
  - **Income rows:** Home Office has −£5.3bn of visa income in DEL rows coded neither resource nor capital. Its March index is 1.34 or 1.56 depending on whether they count.
  - **Unexplained gaps:** Home Office and MoD miss PESA on both releases (−3.3% and −4.7%), so rebuilding the control total from account codes needs work for some departments.
- **Breaks:** K10/K24 source rules, K18, K03 for Home Office.
- **Found by:** both.

### V8. The transfer flag is too narrow, so the cash indices swing (changes a metric)
- **Evidence:** the GOV.UK organisations list (1,274 entries) has no councils, academy trusts or schools. "STUDENT LOANS COMPANY LTD" doesn't match "Student Loans Company" (about £8bn each April). DfE FY 2024-25: **cash March index 0.78, 0.97 or 0.11** depending on how the rule is read. **73%** of DfE "external" spend goes to councils, schools and academies.
- **Breaks:** K07, K08 and K19–K22 (everything on the cash side).
- **Found by:** reviewer A.

### V9. Budget Exchange is already in the plan data, so K13 double counts; HM Treasury records each department's band (changes a metric)
- **Evidence:** OSCAR I has `TYPE_BUDEX` plan records dated at Supplementary Estimates (e.g. DfT −£60m resource and −£40m capital on 16/01/2017), which already reduce K09. OSCAR I also records `BX_VALIDATION_GROUP`. DfT and Home Office are in the medium group, but the KPI doc's computed band puts them in large.
- **Breaks:** K12 and K13, and the KPI doc's claim that the agreed carry-forward isn't visible.
- **Found by:** reviewer B.

### V10. The March index can be negative (minor)
- **Evidence:** Cabinet Office 2025-26: March net spend −£66m, so K03 = −0.61. The edge-case rule only covers a run rate ≤ 0.
- **Found by:** reviewer B.

### V11. File formats and sizes don't match the data model (minor)
- **Evidence:** forecast files are 91-column XLSX with months as `P01`. OSCAR I is pipe-delimited text in 50–115 MB zips (each unpacks to about 3 GB, roughly 15 GB in total), with amounts like `-000000014420995.`. The 2022-23 forecast zip adds an R00 return. The design assumed the 16-column quarterly CSV and about 3 GB in total.
- **Found by:** both.

### V12. Forecast history goes back further than designed (minor, an opportunity)
- **Evidence:** OSCAR I extracts hold in-year returns for 2016-17 (R08–R13 according to one reviewer; R0–R10 in a 40 MB sample according to the other), alongside Plans. Question 3 and K18 could cover **2016-17 to 2021-22**, the years V1 leaves intact.
- **Found by:** both. Corroborated by both reviewers; not rerun by me (the files were too large to re-read in full during the review).

## What held up
- The £25k dates fall within the labelled month (DfT, MoJ, HMPPS, DfE, Home Office checked). HMRC has a CSV for all 120 months.
- OSCAR units are £ thousands. The RDEL excl. depreciation rebuilt from OSCAR matches PESA within 0.5% for DfT, HMRC, DHSC, MoJ and HMT.
- OSCAR I 2021-22 R13 monthly figures match the forecast R13 exactly.
- Outturn is restated between releases, so a rule is needed for which release to use. The idea in the KPI doc was right; the choice of release was wrong (V7).
- The Budget Exchange table in K12 matches the 2025-26 Consolidated Budgeting Guidance.
- Department group codes are stable across OSCAR I and II, which supports the mapping table design.
- dbt-core 1.12.8, dbt-duckdb 1.12.0, duckdb 2.0.1, httpx and python-calamine install and run on arm64. python-calamine read every OSCAR XLSX in memory (up to 56 MB).
- **The March spike is real on an accruals basis** (see the headline).

## Dropped
- Third reviewer: no output.
- Reviewer A: 0 dropped.
- Reviewer B: 0 dropped. Its claim that year-end revisions "land in March" was narrowed in V6: for some departments they are spread across earlier months.

## Not checked
Evidence.dev and Power BI tooling claims, supplier matching and HHI on real data, ODS/XLS £25k files, £25k files for 5 of the 10 departments, and files over the 60 MB read cap (some forecast and OSCAR I zips).

## Proposed fixes (for approval)

| # | Fix | Docs affected |
|---|---|---|
| V1 | **Budget vs actual and late underspend move to 2016-17 to 2021-22** (OSCAR I, where Plans, monthly outturn and forecast returns all exist). Optionally extend to 2022-23 to 2025-26 with a small hand-built seed of final plans (10 departments × 4 years × 2 control totals = 80 figures), each cited to Supplementary Estimates. Which published table to use is a first build task, and the extension is dropped if no reliable source is found. Phasing (Q1) and March detail (Q4) keep all 10 years | ADR 0002 (new ADR 0005), 01, 03 K09–K18, 05 page 3/4 defaults |
| V2 | **Two explicit scopes.** *Group* (the whole departmental group, including ALBs): budget vs actual, forecasts, headline accruals phasing and K24. That's the level budgets and incentives apply to. *Matched* (OSCAR organisations that also publish £25k files, via `map_source_org`): cash vs accruals only | ADR 0002, 03 §1, 04 `dim_department` / mapping |
| V3 | Cash vs accruals compares **like with like**: the £25k spend for matched organisations against OSCAR **non-pay, non-cash-excluded economic categories** (procurement, grants, capital) for the same organisations. New metric K28: **cash coverage** (£25k ÷ comparable OSCAR). The comparison is shown only when coverage is at least 50%, otherwise labelled "not comparable" | 03 K07/K08 + new K28, 05 page 2 |
| V4 | A **release calendar seed** maps each return to its months of outturn (per the HM Treasury guide: the June return holds 2 months, then one more each month), with a per-department arrears override. A department missing, zero or entirely `Locked` in a return gives **null**, never 0. Revisions to actual months are recorded as a data-quality metric | 03 K14–K16, 04 `dim_forecast_return`, `int_oscar_month_outturn` |
| V5 | Status rule: **Confirmed or Locked, case-insensitive**. `Submitted` and `Draft` are used only when no Confirmed or Locked row exists for the same key. Tested by K24 | 03 §1, 04 `stg_oscar_*` |
| V6 | Drop the P13 concept. **Headline K03 uses final-return months P01–P12.** The sensitivity becomes K03 from the **first return in which March is outturn** (before year-end revisions). K06 is redefined as the March year-end revision share (final March − first-outturn March) ÷ final March. Amend ADR 0003 C1. C3 stands (actual = Σ final-return P01–P12) | ADR 0003 (amend), 03 §1, K06, 05 page 2 toggle |
| V7 | Release rules. Budget vs actual uses **the year's own OSCAR I extract** (plans and outturn on the same boundaries). K24 reconciles **latest-release outturn with latest PESA** (current boundaries). K18 compares forecasts with the **final forecast return**, not annual outturn. Department-years with large reorganisation rows are flagged. DEL income rows coded neither resource nor capital are **counted in RDEL**, as control totals do, and Home Office is flagged. The Home Office and MoD reconciliation gaps become a first build investigation | 03 K10, K18, K24, 04 |
| V8 | Replace the yes/no transfer flag with a **recipient sector** classification: central government, local government and schools, NHS, other public sector, private and third sector. Seeded from the GOV.UK organisations list, the **ONS public sector classification guide**, and **Get Information About Schools** (academy trusts). Suffix-insensitive name matching. **Headline cash metrics use private and third sector only** (procurement-like spend). Transfers are shown separately | 03 K19–K22, 04 `int_transfer_flag` → `int_recipient_sector`, `dim_supplier` |
| V9 | K12 takes the band from HM Treasury's **`BX_VALIDATION_GROUP`** where published (OSCAR I years), with the computed band only as a fallback. K13 is redefined: **carry-forward taken** (`TYPE_BUDEX`) vs limit, and **underspend before carry-forward** = U + carry-forward taken | 03 K11–K13 |
| V10 | K03 is null, and labelled "n/a: net credit in March", when March spend ≤ 0 | 03 K03 |
| V11 | Bronze schemas defined **per source era** (OSCAR I pipe text, OSCAR II XLSX, quarterly CSV). OSCAR I zips are stream-unzipped straight to Parquet. Storage estimate updated (about 15 GB raw text, roughly 1–2 GB as Parquet, to measure) | 01, 04 §2, §6 |
| V12 | **Forecast accuracy (K14–K16)** covers every year with forecast returns: 2016-17 to 2021-22 from OSCAR I, and 2021-22 to 2025-26 from the in-year files where they can be read. It doesn't need Plans. **Forecast underspend and late underspend (K17, K18)** need Plans, so they cover 2016-17 to 2021-22 (plus any seeded years from V1). Which returns exist in each year is a first build task | ADR 0002, 03 K16 note, 05 page 4 |

**Applied with these refinements:**
- V3: the comparable-accruals March index got its own ID (K30), and K28 is the coverage gate.
- V4: revisions to reported actuals got their own ID (K29).
- V6/V12: K18 was redefined as **late spend-up** (forecast full-year spend after the December deadline vs at it), so it needs no Plans and covers every forecast year. The plan-based test (expected underspend above vs below the carry-forward limit, K17 vs K12) stays for plan years. The KPI doc notes that K18 and K03 are partly linked by construction.

Once these are applied, a short engineering re-review of the revised docs closes Phase 1.
