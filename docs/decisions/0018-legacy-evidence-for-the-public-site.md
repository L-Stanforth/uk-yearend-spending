# 0018. Legacy Evidence for the public site

Date: 27/12/2026. Status: accepted. Amends [ADR 0001](0001-project-scope-and-tooling.md) (BI) and [ADR 0004](0004-tooling-and-semantic-layer.md) (Node.js for Evidence). Decided in stage 1, chunk 9.

## Context
ADR 0001 chose Evidence.dev for the public demo because it builds a static site from Markdown and SQL, which GitHub Pages hosts for free. When chunk 9 started, Evidence had changed:

- Its template (updated 20/08/2026) marks the npm workflow (`npm run build`, `npm run sources`) as deprecated and points to a new CLI installed with `curl … | sh`. The new docs describe no static export: self-hosting runs `evidence serve`, a server, and must use a direct connector. The connector list has no local DuckDB file or local Parquet; local files are uploaded through Evidence Studio's web UI. Some CLI commands sign in to Evidence Studio, whose pricing page is behind a login.
- The open-source framework the design assumed is still published on npm under MIT (`@evidence-dev/evidence` 40.1.8, last released 06/02/2026) and documented at legacy-docs.evidence.dev. Evidence now calls it "Legacy Evidence" and describes it as a static website generator.

## Options considered
- **A. Legacy Evidence, pinned** (chosen). Keeps doc 05's design and components (DataTable, charts, dropdowns) with the least code. It has had no release for ten months, and its dependencies (Vite 5, Svelte 4) are frozen.
- **B. New Evidence.** No static export and no local DuckDB or Parquet source, so no free GitHub Pages site.
- **C. Quarto dashboard.** Actively maintained and static, but more chart code (Observable Plot) for the same pages.
- **D. Observable Framework.** Static, reads Parquet in the browser with DuckDB-WASM, but its releases have slowed too (last 06/04/2026).

## Decision
1. The site is a Legacy Evidence project in `site/`, with exact pins (`@evidence-dev/evidence` 40.1.8, `@evidence-dev/core-components` 5.4.2, `@evidence-dev/duckdb` 2.0.1) and a committed `package-lock.json`. Only the DuckDB connector is installed.
2. The site reads the pinned data release directly: an in-memory DuckDB source whose queries read `warehouse__<table>.parquet` from `${release_dir}`. The npm scripts default `release_dir` to `../data/release/data-2026-11`, so the tag the site pins is written in one committed place ([ADR 0007](0007-tagged-data-releases.md) point 4); CI points the same queries at a release built from the fixtures.
3. Telemetry is off. Legacy Evidence sends usage events to Segment unless `evidence.settings.json` in the project folder says `"send_anonymous_usage_stats": "no"`; the environment variable alone is ignored once that file exists, so the file is committed and the scripts set the variable as well.

## Consequences
- No security or bug fixes will come from upstream. The site is static, with no server and no user input reaching a database, so the exposure is the build toolchain on my machine and in CI. If the build breaks on a future Node release, Quarto (option C) is the fallback; the marts and the release don't change.
- `npm install` adds 841 packages (732 MB in `site/node_modules`, gitignored).
- Hiring managers see the pages, not the tool, so the choice doesn't change what the portfolio shows. It is worth explaining in an interview as a vendor-risk decision: a pinned, frozen dependency with a named fallback.
