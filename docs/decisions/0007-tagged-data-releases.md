# 0007. Tagged data releases instead of a monthly refresh (until stage 3)

Date: 21/12/2026. Status: accepted. Amends [ADR 0004](0004-tooling-and-semantic-layer.md) D5. Amended by [ADR 0017](0017-release-packaging-and-kpi-check.md) (how a release is packaged; views are rebuilt, not shipped). Amended by [ADR 0033](0033-monthly-schedule-moves-to-phase-4.md) (the monthly schedule moves to Phase 4). Clarified 01/01/2027 (totals that hold a single payment). Decided in the Phase 1 engineering re-review (findings A1, O4 and O5, answered 21/12/2026).

## Context
ADR 0004 D5 chose a small Python CLI run by a **monthly** scheduled GitHub Action to refresh the data and redeploy the site. The engineering re-review found two problems with that.

1. **Nothing changes monthly in stages 1 and 2.** OSCAR outturn, plans and the year's monthly forecast returns all arrive once a year, in HM Treasury's November annual release ([source assessment](../design/01-data-source-assessment.md), lines 84 and 104). A quarterly in-year CSV exists, but the design doesn't use it. Only the £25k files change monthly, and they arrive in stage 3. A monthly job would find new data in about one run in twelve.
2. **Built data had nowhere to live between runs.** The one-off OSCAR I parse (about 15 GB of text) was described as "cached afterwards", but downloaded data is never committed, and GitHub evicts Actions cache entries unused for 7 days. A monthly job would always start empty and re-parse everything.

An automatic refresh would also move the published numbers away from the written finding.

## Options considered
- **A. Keep the monthly schedule from stage 1.** Shows cron scheduling early, but the job does nothing most months, and the numbers can drift from the finding.
- **B. Tagged data releases built by hand; schedule added with stage 3** (chosen).
- **C. Rebuild locally and commit only the marts.** Least code, but it drops CI-built data and weakens the CI/CD story.

## Decision
1. **A data release is a tagged GitHub Release asset** (for example `data-2026-11`). It holds every table with no personal data as Parquet: all OSCAR bronze, silver and gold tables, reference tables and the metric marts. Files are split by era so each stays under GitHub's 2 GB per-file limit.
2. **Never published:** supplier-level and £25k line-level tables (`spend_line_raw`, `stg_spend_line`, `dim_supplier`, `fct_spend_line`). They're rebuilt from source when needed. Test T5 fails the packaging step if any table outside the allowlist is included.
   - **A published total can hold a single payment** (added 01/01/2027, after the stage 3 review). In the November 2026 data that's 312 of `mart_transfers`' 6,352 cells and 90 of the March category totals in `mart_march_detail`. Each gives a department, a period, a sector or category and an amount, and never a supplier, description or transaction number. The payment behind it is already public in the department's own file on GOV.UK. So there's no minimum cell size (small-number suppression).
3. **How a release is made:** a `workflow_dispatch` GitHub Action (or the same CLI run locally) downloads the last data release, ingests only new source files, rebuilds with dbt, runs the tests and publishes a new tagged release. OSCAR I is never re-parsed once it's in a release.
4. **The Evidence site builds from a pinned release tag**, and the written finding cites the same tag, so the site and the finding always describe the same data.
5. **The monthly schedule (cron) is added in stage 3**, when the £25k files make monthly refreshes worthwhile. (Moved to Phase 4 by ADR 0033.) Until then, a release is made after each November OSCAR release.
6. CI on pull requests is unchanged: it never downloads source data and runs everything on the trimmed fixtures (ADR 0004 D6).

## Consequences
- Less CI code in stages 1 and 2. Scheduled orchestration only shows up in stage 3.
- Releases are immutable and versioned, so any published number can be reproduced from its tag. That's a reproducibility pattern worth explaining in an interview: published analysis pinned to a versioned data snapshot.
- Public releases grow to roughly 1–2 GB (estimated; OSCAR I bronze measured 445 MB for six years on 22/12/2026, so likely well under that). The allowlist test (T5) carries more weight because the release is public.
- ADR 0004's other decisions (D1–D4, D6) stand.
