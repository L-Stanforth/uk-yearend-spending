# 0033. The monthly schedule moves to Phase 4

Date: 31/12/2026. Status: accepted. Amends [ADR 0007](0007-tagged-data-releases.md) point 5 (the monthly schedule is added in stage 3). Decided at the end of stage 3 (decision D2 in the stage 3 plan).

## Context
ADR 0007 kept releases manual in stages 1 and 2 and added a monthly cron in stage 3, when the £25k files would make monthly refreshes worthwhile. With stage 3 built, I checked what a monthly run would actually do:
- **Nothing it finds changes a KPI.** The analysis covers FY 2016-17 to 2025-26, and the £25k files are loaded to April 2026 (April is in for K08). A new month from May 2026 belongs to FY 2026-27, whose March index, forecast accuracy and cash comparison also need HM Treasury's November 2027 OSCAR release. The problem ADR 0007 found for stages 1 and 2 applies again: a job that changes nothing most months, and moves the published numbers away from the finding's pinned tag on the months it does.
- **It can't run end to end yet.** ADR 0007 point 3 has a run start from the last data release. No release is on GitHub yet; uploading is Phase 4.
- **The £25k part would be downloaded in full each run.** £25k line-level bronze is never released, so a run would fetch all 2,824 files again (about 1 GB, and about 70 minutes of the 1.5-second pause between requests alone). The full local build peaked at 7.8 GB of memory, so the runner's memory also needs checking.

## Options
1. **Build the schedule now.** A cron and `workflow_dispatch` workflow that can't pass until a release is uploaded.
2. **Move it to Phase 4** (chosen), with the release workflow and the Pages deploy.
3. **Drop the schedule.** Releases stay manual after each November OSCAR release; Phase 4 adds only a manual workflow.

## Decision
Stage 3 ends at chunk 8. Phase 4 builds the release workflow (`workflow_dispatch`: restore the last release, ingest new files, `dbt build`, the release scan, upload) alongside the Pages deploy, and decides then whether a schedule runs it, and how often, once there is a release to restore from and the runner has been measured.

## Consequences
- No workflow code that can't be tested lands in stage 3.
- Releases are still built by hand after each November OSCAR release until Phase 4.
- Phase 4 has to settle three things before any schedule: where the £25k files live between runs (re-download or a cache), whether the build fits the free runner, and whether a scheduled run publishes a release or only reports new files.
