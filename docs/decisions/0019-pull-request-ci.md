# 0019. Pull request CI and SQL lint rules

Date: 27/12/2026. Status: accepted. Builds on [ADR 0004](0004-tooling-and-semantic-layer.md) (CI runs on fixtures only, sqlfluff approved) and [ADR 0007](0007-tagged-data-releases.md) point 6. Decided in stage 1, chunk 10.

## Context
Stage 1 ends with CI on pull requests: ruff, sqlfluff, pytest and dbt build on the fixtures. By chunk 9 most of that already ran inside pytest. A session fixture loads every trimmed fixture into a temporary bronze and runs `dbt build` over it. `test_release.py` packages a release from it (T5), `test_kpi_meta.py` runs `dbt parse` and the K-ID check (T6), and `test_site.py` builds the Evidence site on that release. `test_oscar1.py` streams a Deflate64 member through Info-ZIP `unzip`, which the November 2022 extracts need.

sqlfluff wasn't set up yet. With its default rules it reported 470 findings on the 43 SQL files, most of them clashes with choices the code makes on purpose.

## Options considered
- **One job or a job per check.** Separate jobs show each check as its own status, but each one repeats the uv and Node setup, and the dbt build on the fixtures is shared by four test files. One job, with each check as a named step, is chosen; the failing step still shows in the PR.
- **sqlfluff's dbt templater or plain Jinja.** The dbt templater compiles each model through dbt, so it needs a profile and a parsed project, and adds `sqlfluff-templater-dbt`. Plain Jinja with dbt's builtins (`ref`, `source`, `var`, `config`) and the project's macros lints every file without a warehouse. Plain Jinja is chosen.
- **Default rules or rules set to the house style.** Defaults would force UPPERCASE bronze columns to lower case and reorder select lists. The rules are set to the house style instead, and the remaining findings are fixed in the code.

## Decision
1. `.github/workflows/ci.yml` runs on every pull request (and by hand): `uv sync --locked`, `npm ci` in `site/`, `ruff check`, `ruff format --check`, `sqlfluff lint`, then `pytest`. It never downloads source data. Permissions are read-only, and each action is pinned to a commit hash.
2. On CI (`CI=true`) the site test fails instead of skipping when npm or `site/node_modules` is missing, so a broken Node setup can't pass as a skip.
3. `.sqlfluff` uses the DuckDB dialect and the Jinja templater, with UPPERCASE keywords, functions and literals, lines up to 110 characters (comments exempt), and `ON` conditions on the join's indent. Rules left out, each because the code does it on purpose: CP02 and AL09 (bronze keeps the source's UPPERCASE column names and staging aliases them to lower case), ST06 (columns ordered by grain, then measures), ST07 (`USING` for joins on identically named keys). RF04 stays on, with `release` exempt because renaming that column is a schema change.
4. Existing SQL was brought into line: `sqlfluff fix` for layout and case, and by hand for columns left unqualified in multi-table selects (RF02), keyword aliases (RF04) and two subqueries moved into CTEs (ST05). The warehouse rebuilt from the real bronze matches all 19 tables in release `data-2026-11`, which was built before the change, row for row in both directions, and the three staging views match a fingerprint taken before it. In `mart_spike_test` the gate outcome, the counts and every monthly amount match exactly; its DOUBLE ratios differ by at most 1.2 parts in a trillion, the last-bit noise of parallel summation that was there between builds before any edit.

## Consequences
- A PR can't merge a change that breaks a fixture build, the release allowlist, the K-ID catalogue or the site, or that drifts from the SQL style.
- Deploying the site to GitHub Pages, uploading releases and the MetricFlow `mf query` check aren't part of this workflow. Deployment comes in Phase 4 and the semantic layer in stage 2.
- Pinned action hashes don't update themselves. Dependabot for GitHub Actions would raise PRs for them; it can be added with the remote.
