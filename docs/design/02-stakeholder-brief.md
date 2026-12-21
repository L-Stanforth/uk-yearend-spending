# Stakeholder brief

Phase 1 (design), chunk 2. Drafted 21/12/2026. Builds on [ADR 0002](../decisions/0002-headline-question-sources-and-scope.md). Scope and years updated 21/12/2026 by [ADR 0005](../decisions/0005-design-corrections-from-phase-1-review.md) after the Phase 1 review, and again by [ADR 0006](../decisions/0006-spike-test-pay-control-and-scope.md) (the spike test and all-groups scope).

## Why this exists
Each year, UK central government departments get budgets they mostly lose if they don't spend them. Only 0.75–2% of an underspend can be carried into the next year, and only if declared by about December. Economic theory and US evidence predict a rush to spend before the year ends. I found no published UK measurement of it. This project measures it, tests whether the March spike is a rush to spend or year-end accounting, and checks whether departments' own forecasts see it coming.

## Who it's for

The users are fictional but realistic roles, chosen so the design has someone to serve.

| | Who | What they need | How often |
|---|---|---|---|
| **Primary** | **HM Treasury spending team analyst**, overseeing several departments | Compare departments' phasing, variances and forecast reliability side by side. Spot where to challenge a year-end forecast. | Monthly in Q3–Q4 (Oct–Mar), when forecasts matter most. A year-end review after outturn (May–Jun) |
| Secondary | **Departmental finance business partner** (FP&A) | Drill into one department: how its spend profile, variances and forecast record compare with its peers | Quarterly, and at year-end planning |
| Tertiary | **Informed public** (journalist, researcher, PAC/NAO-minded reader) | A clear answer with honest caveats, through the written finding | One-off |

The **real** audience is a finance / FP&A hiring manager. They shape the README and the write-up, not the dashboard. The dashboard should look like something a finance team would actually use.

## Questions it answers

1. **Phasing:** Is March spending above the run rate for the rest of the year? For which departments, and is it growing or shrinking? Does it look different on a cash basis (£25k payments) and an accruals basis (OSCAR)? And is it **behaviour or bookkeeping**: does non-pay spending rise in March beyond what pay (which can't be rushed) shows? (The spike test, decided in advance in ADR 0006.)
2. **Budget vs actual:** How did each department's final outturn compare with its plans, by control budget (Resource DEL, Capital DEL)? Who underspends, and by how much compared with the carry-forward limit? (FY 2016-17 – 2021-22, the years HM Treasury published Plans.)
3. **Forecast accuracy:** How accurate were departments' in-year forecasts of full-year outturn, and how did accuracy improve towards year end? Are forecasts biased, and does forecast spending jump after the December carry-forward deadline?
4. **What gets bought in March:** Which expense types and suppliers make up the extra March spend? Is March spend more concentrated (fewer, larger payments) than the rest of the year?

## Decisions it supports

- **Where to challenge:** which departments' year-end forecasts deserve scrutiny, e.g. those with a late-found underspend and a history of March spikes.
- **How far to trust forecasts:** a department's track record (bias and error by month) tells the Treasury how much to adjust its latest forecast.
- **Policy:** whether the evidence suggests the carry-forward limits encourage year-end spending. Smaller departments have more generous limits, which gives a natural comparison.
- **Controls:** which spend categories need year-end purchasing controls.

## Planned dashboard pages (outline; wireframes come in a later chunk)

1. **Overview:** the headline answer, one KPI per question, and a department selector.
2. **Phasing:** monthly spend profile by department, March vs run rate, and cash vs accruals.
3. **Budget vs actual:** a variance bridge from plan to outturn, and underspend compared with the carry-forward limit.
4. **Forecast accuracy:** forecast error by month of the year, bias by department, and forecast against outturn over time.
5. **March detail:** expense type and supplier mix, March vs other months, and concentration (HHI).
6. **Data and method:** coverage by department and month, known gaps, the basis and units on every number, and source links.

## Out of scope

- **Judging whether spending is wasteful.** The data shows *when* money is spent, not whether it was good value. Some year-end spending is perfectly sensible: deliveries land, projects finish. The dashboard measures timing and says so.
- Individual people. No supplier-level outputs for sole traders.
- Local government, devolved administrations, parliamentary bodies (whose budgets Parliament sets) and public corporations. Accruals questions 1–3 cover every other central government departmental group (39 in 2019-20), with the 10 named departments as the default view; question 4 covers the 10.
- Judging ALBs on their own. ALBs are counted inside their departmental group (budgets apply at group level), but aren't analysed separately.
- Real-time monitoring. The data arrives with a 1–5 month lag, so the dashboard is built from tagged data releases (refreshed when HM Treasury's annual release lands each November, and monthly once the £25k stage exists), not live.

## What success looks like

- Each of the four questions can be answered for any in-scope department from the dashboard alone.
- Every headline number traces back to its source file, and every chart states its basis (cash or accruals), units and coverage.
- OSCAR outturn totals reconcile to a published Treasury figure within a stated tolerance. The tolerance gets set in the KPI chunk, because OSCAR's own guide says exact reconciliation isn't always possible.
- The written finding gives a clear answer with its uncertainty, including "no spike" or "mostly year-end accounting" if that's what the data shows.

## Assumptions to confirm
- The primary user is a Treasury spending team analyst, not a single department's finance team. This choice favours side-by-side comparison of departments over a deep dive into one.
