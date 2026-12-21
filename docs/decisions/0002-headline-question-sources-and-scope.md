# 0002. Headline question, data sources and scope

Date: 21/12/2026. Status: accepted, **amended by [ADR 0005](0005-design-corrections-from-phase-1-review.md)**: the years per question and the scope (group and matched, not "core and agencies") changed after the Phase 1 review. Scope **amended again by [ADR 0006](0006-spike-test-pay-control-and-scope.md)**: accruals questions 1–3 cover all included departmental groups, with the 10 named departments as the default view.

## Context
ADR 0001 chose UK government spending as the subject, with the March spending spike as the headline. The [data source assessment](../design/01-data-source-assessment.md) found two things:
1. HM Treasury's OSCAR data adds budgets, outturn and monthly forecasts to the £25k payment files.
2. The £25k files are dated by payment (cash), while budgets are measured on accruals. Looking only at the £25k files could put a year-end rush in the wrong month.

## Decision
**Headline question:** Do UK government departments rush to spend before 31 March, and do their own forecasts see it coming?

| # | Sub-question | FP&A method | Main source |
|---|---|---|---|
| 1 | Is March spending above the run rate for the rest of the year? | Phasing / seasonality | OSCAR monthly outturn (accruals), checked against £25k (cash) |
| 2 | How did final outturn compare with plans? | Budget vs actual variance | OSCAR Plans vs Outturn (R13) |
| 3 | Did departments' in-year forecasts anticipate year-end outturn, and do forecast underspends disappear? | Forecast accuracy and bias | OSCAR monthly forecast outturn |
| 4 | What gets bought in March, and from whom? | Spend analytics, supplier concentration | £25k files |

**Sources:** the £25k files, the OSCAR annual releases (Plans and Outturn) and the OSCAR monthly forecast returns. All are under the Open Government Licence v3.0 and found through the GOV.UK Search and Content APIs.

**Scope:**
- Departments: DfT, HMRC, DHSC, Home Office, DfE, Cabinet Office, MoJ, MoD, DWP, HM Treasury.
- Bodies: core department and executive agencies first. ALBs later, if time allows.
- Years: FY 2016-17 to FY 2025-26 for the £25k data and for Plans and Outturn. FY 2021-22 to 2025-26 for forecasts.

## Consequences
- Budget vs actual is compared at **department × control budget** level only, because OSCAR's Plans are less detailed than its Outturn.
- Each department's £25k date basis (payment or invoice date) gets recorded, and the April lag is tested per department.
- Transfers between public bodies are flagged in the model so totals aren't double counted.
- OSCAR forecast files are large (about 0.5 GB a year), so CI runs on a small fixture extract, not the full data.
- Question 3 covers five years, against ten for the others. The dashboard and write-up say so.
- PDF-only files are recorded as known gaps, not parsed.
