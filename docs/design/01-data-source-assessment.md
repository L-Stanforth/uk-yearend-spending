# Data source assessment

Phase 1 (design), chunk 1. Researched 21/12/2026. **Corrected 21/12/2026 after the [Phase 1 review](../reviews/phase-1-design-review.md)**: the OSCAR sections, scope and risks below reflect the review's measurements (see [ADR 0005](../decisions/0005-design-corrections-from-phase-1-review.md)).

Labels used below: **measured** means I checked it against the live data or an official document. **Inferred** means I worked it out from indirect evidence. **To verify** means it's still open.

## Summary

The project is viable, and the data supports a stronger FP&A story than the £25k files alone would.

There are three complementary official sources. All are Open Government Licence v3.0, free, and need no sign-in or API key.

| # | Source | Grain | Basis | Gives us |
|---|---|---|---|---|
| 1 | **Departmental spending over £25,000** (each department, on GOV.UK) | One line per payment (or per invoice line) | **Cash**: dated by payment date | What was bought, from whom, and when it was paid |
| 2 | **OSCAR annual release** (HM Treasury): Plans (OSCAR I extracts, to 2021-22 only) and Outturn | Organisation × sub-segment × account × year (OSCAR I also by month) | **Accruals** (resource accounting) | **Budget vs actual** for every department, 2016-17 – 2021-22 |
| 3 | **OSCAR monthly forecast outturn** (HM Treasury), returns R01–R13 | Organisation × account × month, re-forecast monthly | Accruals | Monthly actuals **and departments' own in-year forecasts** |

The single most important finding is that **cash and accruals time spending differently**. Budgets are scored on an accruals basis, so a department that orders and receives goods by 31 March has used its budget even if it pays in April. The £25k files are dated by *payment*. A year-end rush could therefore show up as an **April** spike in the £25k data. A student analysis of Home Office data found exactly that: spending peaked in April, not March. OSCAR's monthly data is on the accruals basis, so comparing the two sources is what makes the question answerable. It's also a real finance concept to explain in an interview.

### Proposed headline question (for your decision)
> **Do UK government departments rush to spend before 31 March, and do their own forecasts see it coming?**

1. **Phasing:** is March spending above the run rate of the rest of the year? Answered on an accruals basis (OSCAR) and a cash basis (£25k), with the April lag checked.
2. **Budget vs actual:** how did final outturn compare with plans, by department and control total (Resource DEL, Capital DEL)? Who underspends, and by how much?
3. **Forecast accuracy:** how did each department's forecast of full-year outturn change month by month? Do forecast underspends disappear by year end (forecast bias)?
4. **What gets bought in March:** expense type and supplier mix in March compared with other months, and supplier concentration (HHI).

All four are core FP&A methods: phasing, variance analysis, forecast accuracy and spend analytics.

## Source 1: Departmental spending over £25,000

### The rules (measured, from HM Treasury's [guidance for publishing spend over £25,000](https://www.gov.uk/government/publications/guidance-for-publishing-spend-over-25000), last updated 24/11/2017)
- **Scope:** all central government bodies, including departments, agencies and NDPBs. Intelligence agencies, public corporations, Parliament and devolved administrations are exempt.
- **Included:** payments for goods and services, grants, **grant in aid**, expenses, rent, credit notes over £25k, and **transactions with other government bodies**.
- **Excluded or redacted:** paybill (salaries), current military operations, secret services, personal data, commercially confidential settlements, and debt financing.
- **Date:** "should ideally be the payment date". Invoice input date or invoice date are allowed fallbacks. So **the date basis can differ between departments.**
- **Amount:** in sterling, recoverable VAT excluded where possible, credits negative. If an invoice is split across expense codes, each line is published **even if it is under £25k**.
- **Mandatory columns:** Department family, Entity, Date (DD/MM/YYYY), Expense type, Expense area, Supplier, Transaction number, Amount, Description.
- **Voluntary columns:** Supplier postcode, Supplier type (Large / SME / VCS / Public Sector), Contract number, Project code, Expenditure type (admin / programme / grant).
- **Timing:** by the last working day of the following month, in monthly CSV files. Files may be amended later.

### What's actually published (measured, 21/12/2026, via the GOV.UK Search and Content APIs)

**Coverage.** Measured again file by file on 27–28/12/2026 (stage 3 chunk 1), from the manifest `sources/spend25k.csv` that `uk_yearend_spending.ingest.spend25k` builds. These are the months covered in each financial year, with multi-month files expanded:

| Department | 2016-17 | 2017-18 | 2018-19 to 2025-26 | April 2026 | Files | Formats kept |
|---|---|---|---|---|---|---|
| Cabinet Office | 12 | 12 | 12 every year | yes | 127 | CSV, XLSX |
| Education | 12 | 12 | 12 every year | yes | 121 | CSV |
| Transport | 12 | 12 | 12 every year | yes | 121 | CSV, XLSX |
| Health and Social Care | 12 | 12 | 12 every year | yes | 121 | CSV |
| Work and Pensions | 12 | 12 | 12 every year | yes | 123 | CSV |
| HM Revenue & Customs | 12 | 12 | 12 every year | yes | 190 | CSV |
| HM Treasury | 12 | 12 | 12 every year | no (latest March 2026) | 120 | CSV, XLSX |
| Home Office | 12 | 12 | 12 every year | yes | 261 | CSV |
| Ministry of Defence | 12 | **11** (no March 2018) | 12 every year | no (latest March 2026) | 121 | CSV, XLSX, ODS |
| Ministry of Justice | 12 | 12 | 12 every year | yes | 1,593 | CSV, XLSX |

That's 2,824 files and 1.0 GB. Every file downloaded at the size GOV.UK lists. The only month with no file is MoD March 2018 (the 2018 page goes from February to April). Some months have files but aren't complete ([ADR 0034](../decisions/0034-known-gaps-in-the-spend-files.md)). DWP's April to December 2016 files were missed at first: their page is titled "DWP payments over £25,000 for 2016", and discovery only took titles with spend, transaction or expenditure in them. K23 showed the gap in stage 3 chunk 3, and "payments over" titles are now taken too. MoD's 2017-18 cash March index is therefore null. No PDF or ZIP is needed: HMRC's PDFs are either outside the window or duplicated as CSV.

**How the files are found.** Four searches per organisation ("spending over £25,000", "spend over £25,000", "transactions over £25000", "over 25000") return transparency and collection pages. Then the Content API lists each page's attachments, and the month comes from the attachment title, its file name or the page title, in that order. What needed handling:
- **Titles that don't say £25k.** DfT titled its January to October 2017 £25k files "spending over £500". They sit on £25,000 pages, so a "£500" title is excluded only on a page that isn't a £25,000 page.
- **What's excluded:** card spending (GPC, procurement card, and MoJ's card page, which passes a title search because "2025" contains "25"), glossaries, notes, exemptions, and spend control returns (a separate quarterly publication).
- **Two months in one file** ("November and December 2016", MoD), part files (DWP April and August 2020), and annual or part-year files for some Home Office bodies (IOPC, GLAA, SIA).
- **Separate bodies sharing a month:** RCDTS (HMRC's technology subsidiary) beside HMRC, and one file per arm's length body at MoJ (about 15 bodies, from HMCTS and the LAA to the JAC).
- **DExEU's last two months** (December 2019, January 2020) are tagged to the Cabinet Office on GOV.UK. DExEU is its own OSCAR group (DEU077), so silver maps it there.
- **One format per file:** where the same file is attached as CSV and ODS or XLS, CSV is kept.

**Access.** No published rate limit and no key. I use a generic User-Agent (`uk-yearend-spending/0.1`), one request at a time and a 1.5 s pause. Discovery makes about 1,200 requests and takes 30–90 minutes. GOV.UK reset the connection once in three runs, so each request retries twice (after 30 s and 60 s) on a dropped connection, a 429 or a 5xx. The first full download took 78 minutes. A rerun only fetches files that are new or a different size.

**The £500 files.** DfT's £25k files hold every line over £500 (about 85% of lines but 1–3% of value). The guidance also has departments publish the small lines of a split invoice, so a line's size doesn't say whether its payment reached £25,000. Silver has one rule for every department: each published line counts, whatever its size ([ADR 0028](../decisions/0028-spend-lines-in-silver.md)).

**Publishing is inconsistent in ways the ingestion must handle:**
- **Discovery:** some departments publish one GOV.UK page per month (DfT, HMRC, DHSC). Others publish one page per year with many attachments (Home Office, DfE, MoD), or one page holding every month since 2010 (Cabinet Office, 209 files). Titles vary too ("spending over £25,000", "spend over £25,000", "Transactions over £25000"), and so do organisation slugs (`department-for-work-pensions`). **The source list must be config per department, not one search.**
- **Lags:** DHSC published June 2026 data in late November 2026, about 5 months late against a 1-month rule. MoD's latest file is March 2026.
- **Headers differ:** `Amount`, ` Amount ` (padded) and ` £ ` (the pound sign as a column name). Also `Date` vs `Payment Date`, `Transaction No` vs `Transaction number`, `Item Text` vs `Description`, and an extra `Ref` column (Cabinet Office).
- **Encoding:** `£` appears as an invalid UTF-8 byte (Windows-1252) in DfT and HMPPS files.
- **Amounts:** `"£623,189,243.00"`, `"130,196.14"`, `25842.67`, `-38280`, and `"-55,725.00"`: currency symbols, thousands separators, and no fixed number of decimals.
- **Dates:** `28/08/2026` and `01-Oct-26`.
- **Nulls:** `#`, `Not Available` and blank. Trailing empty columns (HMPPS has about 20).
- **Entities:** Home Office files mix the core department with arm's length bodies (e.g. the Independent Office for Police Conduct), and the Entity field varies (`Core`, `CAB`, `MoJ`).

### Data quality issues that shape the model
- **Transfers between public bodies dominate the totals.** DfT's largest August 2026 lines are £623m grant in aid to Network Rail and £510m to National Highways. Those bodies then spend the money and may publish their own £25k data. Unless we **flag transfers between public bodies** (using `Expense type`, the supplier name matched against the GOV.UK list of organisations, and `Supplier type` where present), we double count and the totals are meaningless.
- **Supplier names aren't standardised.** The guidance says variants "will appear in the published record". Matching them is a known hard problem. Postcodes help where present. VAT numbers are collected but not published.
- **Capital vs resource:** DfT HS2 lines are "Assets Under Construction". These need separating from day-to-day running costs.
- **Revisions:** files can be re-published, so ingestion must detect changed files (e.g. by hash) and replace them, never append duplicates.
- **Sole traders:** supplier names can be individuals. Outputs at supplier level should only show organisations.

### Volume (inferred)
Monthly files range from about 0.1 MB (Cabinet Office) to 6 MB (DfE). Measured: 2,824 files and **1.0 GB** for FY 2016-17 to April 2026, more files than the 1,300 I estimated because MoJ publishes one per arm's length body. DfE is half the volume (491 MB). DuckDB handles that comfortably on a laptop.

## Source 2: OSCAR annual release (Plans and Outturn)

Measured, from HM Treasury's [OSCAR annual release November 2026](https://www.gov.uk/government/publications/oscar-annual-release-november-2026) and its "Understanding the OSCAR Data Release 2026" document.

- **Contents, two eras (corrected by the review, V1, V11):**
  - **OSCAR II annual files** (releases from November 2023; one XLSX per year, 11–16 MB): **Outturn only**, `VERSION_CODE = 'Outturn'`, `MONTH = 'P00'` (measured on the 2024-25 file: 39,203 rows, all Outturn). **No Plans are published for 2022-23 onwards.**
  - **OSCAR I extracts** (releases to 2022, years to 2021-22): pipe-delimited text in 50–115 MB zips, each about 3 GB unpacked, amounts like `-000000014420995.`. They hold **Plans** (with effective dates, including `TYPE_BUDEX` Budget Exchange records and `BX_VALIDATION_GROUP`), **monthly outturn** (April–March plus Period 0) and in-year forecast returns. Earlier annual releases go back to 2013 and are listed in the [OSCAR collection](https://www.gov.uk/government/collections/hmt-oscar-publishing-from-the-database) (68 releases).
- **Fields:** Type (reason for change), Status, Month, Account Level 5, Sub-segment, Organisation (including ALBs), Counter-party, Effective date, plus control budget fields (DEL/AME, Resource/Capital, Admin/Programme).
- **Units: £ thousands.**
- **Traps (quoted):**
  - Records exist at several statuses ("draft, proposed and confirmed ... are all separately held records"). Summing without filtering can make totals "several times higher than the real figure". **Filter by Version and Status.** The review found whole departments marked **`Locked`** rather than Confirmed (Home Office, HMRC and Cabinet Office in the 2021-22 final return), and OSCAR I writes statuses in capitals. The rule is Confirmed or Locked, case-insensitive (V5).
  - "Departments may record data for Plans at a less detailed level than for Outturn", so detailed comparisons of plans and outturn "will not necessarily reflect genuine over- or under-spends". **Budget vs actual must be done at department × control budget level, not sub-segment level.**
  - Outturn is restated for machinery of government changes, but Plans for past years "are fixed at the end of each year". Comparing across years therefore needs care.
  - The guide mentions Period 13 and 14, but **no published file contains them** (V6). Forecast files have P01–P12, OSCAR II annual files P00, OSCAR I April–March plus Period 0. Year-end revisions are folded into the months: into March for some departments (MoD +£1.2bn between R11 and R13), spread across earlier months for others.
  - **Scope (V2):** figures cover the whole departmental group, ALBs included. ALBs are 94% of DHSC's DEL excl. depreciation (NHS trusts), 68% of DfT's (Network Rail) and 43% of DfE's (academies) in 2024-25.
  - **Income rows (V7):** some DEL rows are coded neither resource nor capital, e.g. £5.3bn of Home Office visa income in 2025-26. Control totals count them in RDEL.

## Source 3: OSCAR monthly forecast outturn (MFO)

- **What it is (measured):** "Each return comprises data for all twelve months of the current financial year, the initial return in June comprising two outturn months and ten forecast months. Each subsequent return will contain an additional outturn month and one fewer forecast month." Forecast returns "are never changed", so each one is a snapshot of what the department believed at that time.
- **Why it matters:** it is real FP&A forecast data. It supports forecast accuracy analysis (e.g. MAPE, the mean absolute percentage error, and bias by forecast horizon) and shows whether forecast underspends shrink as March nears.
- **Size (measured):** the 13 returns for 2025-26 total **620 MB of XLSX**. That is too heavy to download in every CI run, so CI will use a small fixture extract. "Some departments ... supply monthly data either one or two month in arrears."
- **History (measured, partly inferred):** each annual release carries the latest year's forecast returns. The OSCAR guide says Forecast Outturn is "referred to as In-Year Returns in the OSCAR Version dimension". Before 2026 they were shipped as one "In Year" file: a 469 MB zip for 2024-25 (November 2025 release) and a 75 MB zip for 2021-22 (November 2022 release). The November 2023 and 2024 releases have the same number of files, so I've **inferred** they contain the 2022-23 and 2023-24 returns. That gives **at least five years of forecast history (2021-22 to 2025-26)**. **The review found OSCAR I extracts also hold in-year returns from 2016-17** (V12), so forecast history may cover all 10 years; which returns exist each year is a build task.
- **Format (measured by the review, V4, V11):** each forecast XLSX has 91 columns, months `P01`–`P12`, and `VERSION_CODE = 'Forecast'` throughout. **The return number is only in the file name**, and nothing marks which months are outturn, so a release calendar seed supplies it. Departments can be missing from a return (MoD in 2025-26 R01) or entirely `Locked` (MoJ in R09). The 2022-23 zip adds an R00 return.
- A separate **quarterly in-year dataset** (CSV, about 4.6 MB) covers the current year. It's useful for keeping the dashboard current, but MFO makes it unnecessary for the analysis.

## Reference source: departmental annual reports and accounts

- **What it is:** each department's annual report and accounts, laid before Parliament and published on GOV.UK as PDFs. Its staff report gives the departmental group's audited staff costs, which K35 compares with OSCAR's RDEL pay.
- **What's used (measured, 26/12/2026):** 20 reports, the 10 named departments for 2018-19 and 2023-24, one PDF each (the web version where there's a choice; MoD 2018-19 is the errata-corrected edition, HM Treasury 2018-19 includes its correction slip). They're listed with sizes and hashes in `sources/annual_reports.csv`. Only the 20 figures, with page citations, are committed (`pay_accounts_check`); the PDFs stay in `data/landing/`.
- **Format:** most staff cost tables have a text layer; DHSC's are images, so its two figures were read from the rendered pages. Tables end on different lines (after recoveries, after capitalised staff costs), so the seed records what each figure includes ([ADR 0016](../decisions/0016-pay-vs-accounts-check.md)).
- **Licence:** published on GOV.UK under the Open Government Licence v3.0 unless a report says otherwise; none of the 20 does in the pages used.

## Reference source: PESA and Public Spending Statistics (HM Treasury)

- **What it is (measured, 24/12/2026, via the GOV.UK Content API):** Public Expenditure Statistical Analyses (PESA) is HM Treasury's yearly publication of departmental budgets and total expenditure on services: recent outturn, estimates for the latest year and plans. [PESA 2026](https://www.gov.uk/government/statistics/public-expenditure-statistical-analyses-2026) was published on 16/07/2026, with its tables as one XLSX per chapter (Chapter 1, departmental budgets, is 119 KB). The **Public Spending Statistics** releases update the same analyses in between: [November 2026](https://www.gov.uk/government/statistics/public-spending-statistics-release-november-2026) (18/11/2026) has a 57 KB budget tables workbook. GOV.UK files both as national statistics, and the November release calls itself accredited official statistics.
- **Why it matters:** it's HM Treasury's own published outturn by department, so it is the target for **K24**: our latest-release OSCAR outturn (RDEL excluding depreciation, and CDEL) should reproduce it within ±1% or £50m. A gap points at our pipeline or at a boundary difference.
- **Which edition:** the November 2026 tables come from the same OSCAR data as the November 2026 annual release, so they're the headline target. PESA July 2026 used provisional figures for 2025-26, so it's reported alongside, to show what changed since.
- **Cadence:** PESA each July; Public Spending Statistics releases in between (February, May, July and November in 2026).
- **Format (measured, 24/12/2026):** the November workbook has 10 sheets (Table_1 to Table_7, Table_8_(a) to (c)); PESA's Chapter 1 has 16 (Table_1_1 to Table_1_14, with 1.13 split in three). Each sheet has its title in A1 and its unit at the end of row 2 (£ million; Table 8 £ billion; Table_7 states none). Years run across row 4, with outturn or plans in row 5. Section headings are label-only rows, footnotes sit at the bottom, and only titles and footnotes are merged. Labels keep footnote markers ("Scottish Government (1)") and trailing spaces; a dash means nil. PESA's Table 1.3 repeats its department labels in a DEL and an AME section.
- **Boundaries:** Resource DEL is shown as one total, because the depreciation ringfence moved to resource AME (footnote 1). The published outturn counts only Confirmed and Locked returns and leaves out DEL income rows coded neither resource nor capital (Home Office visa income), so K24 builds OSCAR's side the same way ([ADR 0015](../decisions/0015-reconciliation-rules.md)). The OSCAR 2024-25 annual file has no Scottish Government outturn beyond its `TYPE_BRC` rows.

## Reference source: Supplementary Estimates (HM Treasury)

- **What it is (measured, 27/12/2026, via the GOV.UK Search and Content APIs):** each February HM Treasury publishes the year's Supplementary Estimates, the last change Parliament votes to each department's budget before year end ([Supplementary Estimates 2021-22](https://www.gov.uk/government/publications/supplementary-estimates-2021-22), for example). It's the point at which a department must declare any Budget Exchange carry-forward.
- **What I use:** the publication date (`first_published_at`) for each plan year, 2016-17 to 2021-22, in the `supplementary_estimates` seed: 09/02/2017, 07/02/2018, 11/02/2019, 12/02/2020, 22/02/2021 and 22/02/2022. K09 takes the plan as at that date.
- **And, as K09's benchmark ([ADR 0023](../decisions/0023-budget-outturn-benchmark-and-carry-forward.md)):** each named department's final limits, in the `estimates_limits` seed with the table and page or sheet row of every figure. The files are listed with their sizes and SHA-256 in `sources/supplementary_estimates.csv` and kept in `data/landing/` (not committed):
  - 2016-17 to 2018-19: the Supplementary Estimates PDF, Table 3 (Resource DEL) and Table 5 (Capital DEL), Revised Total column, £'000. These are RDEL **including** depreciation.
  - 2019-20: the summary tables workbook, sheets T3 and T5, same columns.
  - 2020-21 and 2021-22: the departmental budget tables workbook, sheets RDEL including depreciation, RDEL excluding depreciation and CDEL, £ billion. (The 2020-21 summary tables workbook was downloaded too but isn't used.)
  - Estimates name individual Supply Estimates, so a figure is for the department's Estimate, not always its whole OSCAR group (Table 3's footnote says the Treasury may group departments for DEL control). For the named 10 the two match within tolerance in 131 of 140 comparisons.
- **What the data shows:** OSCAR I's carry-forward (`TYPE_BUDEX`) plan records are dated in mid to late January, before each publication date, and the December return (R8) is the last return submitted before them. That makes R8 the `r_SE` return ([ADR 0021](../decisions/0021-r-se-and-supplementary-estimates-dates.md)).

## Reference source: Consolidated Budgeting Guidance (HM Treasury)

- **What it is:** HM Treasury's annual rules for departmental budgets. Chapter 2 (2016-17 to 2019-20) or chapter 1 (2020-21, 2021-22) sets the Budget Exchange carry-forward rules. The six PDFs are listed with their sizes and SHA-256 in `sources/budgeting_guidance.csv`.
- **What I use:** the Budget Exchange limits table in each year (Table 2.A: 2016-17 p34, 2017-18 p34, 2018-19 p37, 2019-20 p36; Table 1.B: 2020-21 p21, 2021-22 p21), in the `budget_exchange_rates` seed. The rates are the same every year: 0.75% of RDEL and 1.5% of CDEL over £14bn of total DEL, 1% and 2% from £2bn to £14bn, 2% and 4% under £2bn.
- **Rules that shape K13 (measured in the 2016-17 text, unchanged later):** the limit is "a percentage of Resource DEL and Capital DEL in the year"; approval up to it is automatic, and HM Treasury can agree more (§2.6); any carry-forward brought in from the previous year is netted off what can be carried into the next (§2.9); the surrender goes through the Supplementary Estimate and the drawdown comes at the next Main Estimate (§2.12).

## Reference source: ONS public sector classification guide

- **What it is (measured, 28/12/2026):** the Office for National Statistics' list of every body it has classified to a sector for the national accounts, with the sector, its ESA 2010 code, the date the classification applies from, any previous classification, and the sponsoring department. The [December 2026 edition](https://www.ons.gov.uk/methodology/classificationsandstandards/economicstatisticsclassifications/introductiontoeconomicstatisticsclassifications) is one 745 KB XLSX; its "Organisation|Institutional Unit" sheet has 3,382 bodies. Disbanded bodies stay in with the ESA code "Disbanded or Deleted Entity". Classes of body are listed en bloc rather than one by one (academies, FE colleges, NHS trusts, councils, police and crime commissioners).
- **Use:** K19 step 3 and the name rules of step 4 ([ADR 0029](../decisions/0029-recipient-sector.md)). The edition is pinned by sha256 in `sources/reference_pscg.csv`; the loader stops if the sheet's header changes.
- **Access:** one file from `www.ons.gov.uk`, which publishes no robots.txt (checked 28/12/2026) and needs no key. Updated monthly; I'll move the pin with each data release.

## Reference source: GOV.UK organisations

- **What it is (measured, 28/12/2026):** the [GOV.UK Organisations API](https://www.gov.uk/api/organisations) lists every organisation with a GOV.UK presence, 1,274 in 64 pages of 20, including 604 closed bodies (Public Health England, the Education Funding Agency) with the bodies that replaced them. Each has a title, abbreviation, type (ministerial department, executive agency, public corporation and others) and status.
- **Use:** K19 step 3, for central government bodies the ONS guide names differently. `uk_yearend_spending.ingest.organisations` snapshots it to one JSON file sorted by slug, so an unchanged list isn't loaded twice.
- **Access:** the same public API family as discovery, no key, one request at a time with the 1.5 s pause.

## Reference source considered: Get Information About Schools

- The Department for Education's register of schools and academy trusts was doc 03's plan for matching schools. Its download site's robots.txt disallows every path, so it isn't used. The ONS guide's en-bloc classes cover the same bodies by name (ADR 0029).

## Context sources

- **Why departments might rush: Budget Exchange.** Departments can carry a forecast underspend into the next year, but only within a limit set by department size (measured, from [Consolidated Budgeting Guidance 2025-26](https://www.gov.uk/government/publications/consolidated-budgeting-guidance-2025-to-2026/consolidated-budgeting-guidance-2025-26)):

  | Total DEL | Resource DEL | Capital DEL |
  |---|---|---|
  | under £2bn | 2% | 4% |
  | £2bn – £14bn | 1% | 2% |
  | over £14bn | 0.75% | 1.5% |

  It must be declared by the Supplementary Estimates (around November and December), and "There is no scope to carry forward underspends that are not forecast in advance". That gives a testable prediction: **a late-discovered underspend has to be spent or lost, so departments that forecast an underspend late should show bigger March spikes.** Large departments have lower carry-forward limits, so they might show stronger effects.
- **Prior research (US):** Liebman & Mahoney, *Do Expiring Budgets Lead to Wasteful Year-End Spending?* (American Economic Review 2017; [NBER w19481](https://www.nber.org/papers/w19481)). Federal agencies spend about 4.9× the usual weekly rate in the last week of the fiscal year. The one agency allowed to carry IT funds forward shows no spike. This is the method to cite and adapt.
- **Prior UK work:** I found no NAO or Institute for Government study measuring a UK March spike. Searches turned up advocacy claims of "20–40% spikes" with no sources. There is also a [student project on Home Office data](https://github.com/karanbhatt99/UK-gov-spend-analysis) (one department, one year, Power BI) that found an April peak. **How this project differs:** 10 departments over about 10 years, cash compared with accruals, budget vs actual and forecast data, and transfers between public bodies handled properly.

## Licence and terms

- All sources, PESA, Public Spending Statistics, the Supplementary Estimates, the ONS public sector classification guide and the GOV.UK organisations list included: **Open Government Licence v3.0**. The README must carry the attribution statement "Contains public sector information licensed under the Open Government Licence v3.0."
- GOV.UK Search and Content APIs: public, no key. No published rate limit found (checked again 28/12/2026). Ingestion makes one request at a time, with a 1.5 s pause, a generic User-Agent and two retries on a dropped connection, a 429 or a 5xx.
- No scraping of HTML pages is needed. File discovery goes through the APIs, and downloads come from `assets.publishing.service.gov.uk`.

## Proposed scope

| | Proposal | Why |
|---|---|---|
| Departments | DfT, HMRC, DHSC, Home Office, DfE, Cabinet Office, MoJ, MoD, DWP, HM Treasury | Measured near-complete coverage. A mix of large and small departments, and therefore of carry-forward limits. |
| Years (£25k) | FY 2016-17 to FY 2025-26 (10 financial years) | Complete for all 10 except MoD March 2018 (measured file by file, 28/12/2026) |
| Years (OSCAR) | Monthly outturn FY 2016-17 to 2025-26. **Plans FY 2016-17 to 2021-22 only** (plus a cited seed for later years if a reliable source exists). Forecasts in every year where returns exist | Plans aren't published after 2021-22 (V1). See [ADR 0005](../decisions/0005-design-corrections-from-phase-1-review.md) |
| Scope | **Group** (whole departmental group, ALBs included) for budgets, forecasts and accruals phasing. **Matched** (organisations in both sources) for the cash vs accruals comparison only | Budgets apply at group level; the £25k files cover only part of the group (V2, V3) |

## Risks and open questions

| Risk | Impact | Mitigation |
|---|---|---|
| No Plans after 2021-22 (V1) | Budget vs actual covers 6 years, not 10, and not the latest year | Use OSCAR I for 2016-17 – 2021-22. Look for a published final-plans table for later years; drop the extension if none is reliable |
| Forecast formats differ by era (OSCAR I text, "In Year" zips, 13 XLSX files from 2026) and carry no outturn marker | Wrong horizons, false −100% errors | Bronze per era. Release calendar seed. Missing or Locked-only returns give null |
| £25k covers a small share of comparable spending (Home Office 22%, V3) | Cash vs accruals gaps read as timing when they're coverage | Compare like with like (non-pay, matched organisations, no payments to central government or NHS recipients) and gate on 0.5 ≤ K28 ≤ 2.0 ([ADR 0030](../decisions/0030-cash-vs-accruals.md)) |
| Release vintage and reorganisations (DfE→DWP £4.5bn in 2025-26, V7) | False variances and late underspends | Plans and outturn from the same extract; forecasts compared only with forecasts; K24 on latest release vs latest PESA |
| Date basis differs by department (payment vs invoice date) | Phasing comparisons skewed | Recorded per department in `spend25k_date_basis` from every file's date header and all 762 pages (28/12/2026): only the Home Office's pages state a basis (invoice date for most payments to other government departments, accounting date for grants); MoD and HM Treasury head theirs payment date. K08 is reported per department ([ADR 0030](../decisions/0030-cash-vs-accruals.md)) |
| Transfers between public bodies misclassified (DfE cash March index 0.11–0.97 depending on the rule, V8) | Totals double counted, cash indices unstable | Recipient sector classification from the ONS public sector classification guide (its en-bloc classes stand in for Get Information About Schools) and the GOV.UK organisations list, suffix-insensitive matching, top suppliers reviewed by hand (ADR 0029). Headline cash metrics use private and third sector only |
| Old files in PDF or XLS | Gaps or extra parsing work | Skip PDFs (record them as known gaps). Parse XLS, XLSX and ODS |
| OSCAR files are large (OSCAR I about 15 GB unpacked) | Slow ingestion, CI limits | Stream-unzip straight to Parquet. Cache locally. CI runs on a small fixture extract |
| Reorganisations (e.g. BEIS split, 2023) | Breaks in department series | The chosen departments were mostly stable. Document any changes |

## Sources

- [How to publish central government transparency data](https://www.gov.uk/government/collections/how-to-publish-central-government-transparency-data)
- [How to publish central government spending over £25,000](https://www.gov.uk/guidance/how-to-publish-central-government-spending-over-25000)
- [HM Treasury: guidance for publishing spend over £25,000](https://www.gov.uk/government/publications/guidance-for-publishing-spend-over-25000)
- [OSCAR collection](https://www.gov.uk/government/collections/hmt-oscar-publishing-from-the-database), [OSCAR annual release November 2026](https://www.gov.uk/government/publications/oscar-annual-release-november-2026), [OSCAR in-year dataset guidance, September 2026](https://www.gov.uk/government/publications/oscar-ii-publishing-data-from-the-database-september-2026/oscar-in-year-dataset-guidance)
- [Consolidated Budgeting Guidance 2025-26](https://www.gov.uk/government/publications/consolidated-budgeting-guidance-2025-to-2026/consolidated-budgeting-guidance-2025-26)
- [Liebman & Mahoney, NBER w19481](https://www.nber.org/papers/w19481)
- [karanbhatt99/UK-gov-spend-analysis](https://github.com/karanbhatt99/UK-gov-spend-analysis)
- Sample files read: DfT Aug 2026, HMRC Oct 2026, DHSC Jun 2026, Home Office Sep 2026, DfE Sep 2026, Cabinet Office Oct 2026, HMPPS Mar 2026 (first lines only)
