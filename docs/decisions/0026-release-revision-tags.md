# 0026. Revision tags for a rebuilt data release

Date: 27/12/2026. Status: accepted. Amends [ADR 0007](0007-tagged-data-releases.md) and [ADR 0017](0017-release-packaging-and-kpi-check.md) (tag names). Decided in stage 2, chunk 7.

## Context
A release tag is named after the November OSCAR release its data comes from (`data-2026-11`), and tags are immutable (ADR 0017). Stage 2 adds new tables (budget, forecasts, revisions, the wording rule) built from the same November 2026 OSCAR data, so the site needs a new release. `data-2026-11` already exists. It was never uploaded, but the site and the stage 1 checks were pinned to it.

## Options
1. **`data-2026-12`.** No code change, but there's no December OSCAR release, so the name would say the data is newer than it is.
2. **Rebuild `data-2026-11` in place.** No code change, but it breaks immutability: anything pinned to the old build would change without its tag changing.
3. **A revision suffix, `data-2026-11-r2`.** The name still says which OSCAR release the data comes from, and the old tag stays as it was.

## Decision
Option 3. A tag is `data-YYYY-MM` for the first build from a November OSCAR release and `data-YYYY-MM-rN` (N from 2) for each rebuild of it with new tables or fixed models. `release.py` checks the pattern; `-r0`, `-r1` and leading zeros are rejected. The site's tag query reads the suffix. The stage 2 release is `data-2026-11-r2`, and the site pins it.

## Consequences
- Each tag still names its source data, and no tag is rebuilt.
- A finding or page quoting a number names the full tag, suffix included.
- `data-2026-11` stays on disk as the stage 1 build and is never uploaded; the first upload (Phase 4) is the latest revision.
