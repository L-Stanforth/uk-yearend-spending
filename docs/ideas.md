# Finance analytics project: shortlist

Status: **decided 21/12/2026**: idea B (government spending), hybrid BI, free only, aimed at finance / FP&A analyst roles. See [ADR 0001](decisions/0001-project-scope-and-tooling.md). The rest of this file is kept as the record of the options considered.

## What the portfolio already shows

| Project | Leans towards | Data |
|---|---|---|
| UFC peak age | Statistics / data science (Bradley–Terry, bootstrap), dbt + Postgres | Real, public |
| Quote-to-cash lakehouse | Data engineering (medallion, SCD2, Dagster), Streamlit | Synthetic |

The gap this project fills: **analytics**. That means a business question, metric definitions, a semantic model, a dashboard that answers the question, and a written finding. The engineering can stay lighter than in Q2C.

## Skills an analytics project should show

- **KPI definitions and a semantic layer**: every metric defined once, in code, with tests (dbt semantic layer / MetricFlow, or a Power BI semantic model in TMDL).
- **Dimensional modelling for BI**: a star schema built for slicing, with conformed dimensions and a proper date dimension (fiscal calendar).
- **Time intelligence**: YTD, rolling 12 months, prior year, period-over-period.
- **Finance analysis methods**: variance analysis (price/volume/mix), contribution analysis, ratio analysis, cohort or concentration analysis.
- **Data storytelling**: a dashboard designed for a named audience and question, plus a written finding.
- **Analytics CI/CD**: SQL linting, dbt tests on every PR, semantic model rule checks (e.g. Best Practice Analyzer), automatic deployment of the dashboard.

## The five candidates

### A. Management accounts and FP&A pack (synthetic company)
**Question:** "Why are we over or under budget this month, and where will we land at year end?"
- Synthetic general ledger for a fictional mid-size company, on a Business Central–style chart of accounts, with budget and forecast versions.
- Outputs: P&L, budget vs actual vs forecast, price/volume/mix variance bridge, cash flow, row-level security by cost centre.
- **Why:** this is the classic finance analyst / FP&A deliverable, and it ties to your Business Central experience. It's what finance hiring managers recognise straight away.
- **Against:** synthetic data again (like Q2C), so the "finding" is one you built in yourself. The analysis is only as interesting as the generator.

### B. UK government spending over £25k
**Question:** "Do UK government departments rush to spend in March?" (the year-end spending spike), plus supplier concentration.
- Real data: departments publish monthly CSVs of every payment over £25k (data.gov.uk, Open Government Licence).
- Outputs: spend by department, category and supplier over time; a March-spike test per department; supplier concentration (HHI, top-10 share).
- **Why:** real, messy data with a testable hypothesis, like the UFC project. Supplier name matching (entity resolution) is a strong talking point.
- **Against:** publishing is inconsistent (formats differ by department, some months are missing), so a lot of time goes on cleaning. It's public sector finance, not corporate finance.

### C. UK inflation decomposition ("what's driving inflation, and what's *my* inflation?")
**Question:** "Which goods and services drove UK inflation since 2020, and how different is inflation for different households?"
- Real data: ONS CPI item indices, weights and price quotes (Open Government Licence). Bank of England Bank Rate for context.
- Outputs: contribution-to-inflation charts by category, a personal inflation calculator built from a spending profile, and item-level price trends.
- **Why:** clean-ish real data, a question everyone understands, and a real method to get right (weighted contributions, chain-linked indices).
- **Against:** it's macroeconomics more than business finance. Chain-linking is easy to get subtly wrong (I'd want to check the ONS method notes before promising anything).

### D. Company financial statement benchmarking (SEC EDGAR)
**Question:** "How do companies in one sector compare on margins, returns and leverage, and what explains the gap?" (DuPont analysis)
- Real data: SEC EDGAR XBRL `companyfacts` API (free and public; the SEC asks automated clients to send a User-Agent with contact details).
- Outputs: ratio analysis, DuPont decomposition of ROE, peer benchmarking, trends over 10+ years.
- **Why:** classic corporate finance analytics on real numbers. Mapping XBRL tags to standard line items is a meaningful modelling problem.
- **Against:** companies use different XBRL tags for the same item, so normalisation is hard. US companies, not UK (Companies House iXBRL accounts are much harder to parse). It has to be framed as financial statement analysis, never stock picking.

### E. UK housing and mortgage affordability
**Question:** "Where in England and Wales has buying a home become least affordable, and how much of that is prices versus interest rates?"
- Real data: HM Land Registry Price Paid Data (~30m rows, Open Government Licence), ONS earnings by local authority, Bank of England mortgage rates.
- Outputs: affordability ratio and repayment-to-income by local authority over time, maps, and a split of the change into price effect and rate effect.
- **Why:** real, large data (a reason to care about performance), maps, and a decomposition method (like variance analysis).
- **Against:** finance-adjacent rather than finance. Price Paid Data includes addresses, so the project must aggregate (no property-level maps).

## Quick comparison

| | A. FP&A pack | B. Gov spending | C. Inflation | D. EDGAR ratios | E. Affordability |
|---|---|---|---|---|---|
| Data | Synthetic | Real, messy | Real, clean-ish | Real, semi-structured | Real, large |
| Finance-ness | Corporate (FP&A) | Public sector | Macro | Corporate | Personal / housing |
| Testable question | Built-in | Strong | Medium | Medium | Strong |
| Overlap with existing projects | Some (synthetic, like Q2C) | Low | Low | Low | Low |
| Ties to your day job | High (Business Central) | Low | Low | Medium | Low |
| Hardest part | Realistic generator | Cleaning, supplier matching | Index method | Tag normalisation | Data volume, decomposition |

## The BI tool decision (needed whichever idea is chosen)

| Option | For | Against |
|---|---|---|
| **Power BI** (PBIP + TMDL in git, Best Practice Analyzer, Fabric deployment pipelines) | What Microsoft-stack analytics roles ask for. A real analytics CI/CD story. | Power BI Desktop is **Windows-only**. On your Mac it needs a Windows VM (Parallels) or Fabric's web authoring. Publishing to the web needs a licence, so a free public demo is awkward. I'm not certain of current Fabric trial terms or how well Desktop runs on Windows on ARM; we'd check both before committing. |
| **Evidence.dev** (SQL + Markdown, builds a static site) | Analytics as code, so CI/CD is natural. Free live demo on GitHub Pages that hiring managers can click. Runs natively on macOS. | Less recognised than Power BI in job adverts. |
| **Streamlit** | You already know it. | Repeats Q2C, so it shows nothing new. |

A hybrid works too: dbt + DuckDB as the shared model, Evidence for the public demo, and a Power BI semantic model on top of the same gold layer for the Microsoft story.

## Proposed phases (once an idea is chosen)

1. **Design**: stakeholder brief (audience, questions, decisions it supports), KPI definitions, data source assessment (licence, refresh, quality), data model, dashboard wireframes, ADRs.
2. **Build**: ingestion, dbt models with tests, semantic layer / metrics, dashboard.
3. **Review**: code review, data validation of every headline number, accessibility review of the dashboard.
4. **CI/CD**: GitHub Actions for linting, `dbt build` on PRs, semantic model checks, deployment on merge.
5. **Write-up**: README written for a hiring manager, the finding, an interview guide.
