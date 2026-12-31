# 0017. How a data release is packaged, and how T6 handles metrics not built yet

Date: 27/12/2026. Status: accepted. Amends [ADR 0007](0007-tagged-data-releases.md) (what a release holds) and doc 04's tests T5 and T6. Decided in stage 1, chunk 8.

## Context
ADR 0007 says a data release holds every table with no personal data as Parquet, and test T5 fails the packaging step if a table outside the allowlist is included. Doc 04 says T6 checks, after `dbt parse`, that the K-IDs in column `meta` match doc 03's catalogue both ways. Building them raised three questions:

1. **An allowlist of what to ship can't catch what it doesn't list.** If the packager only exports the tables on the list, T5 can never fail: a new table with supplier names would simply be left out of the release unnoticed, and the list would drift from the warehouse.
2. **Views.** The three staging views (`stg_oscar`, `stg_oscar_annual`, `stg_reference_pesa`) are queries over bronze. Exporting `stg_oscar` would write every OSCAR row a second time.
3. **"Both ways" fails until stage 3.** Doc 03 catalogues 41 metric IDs (K01 to K37 plus four first-reported variants), and stage 1 tags 19 of them; the other 22 come with stages 2 and 3. A check that every catalogue K-ID is tagged in a model can't pass yet, and a check that skips untagged K-IDs would never notice a built metric that lost its tag.

## Decision
1. **T5 classifies everything it finds, and fails closed.** The packager lists every bronze table and every warehouse relation, and looks each up in the committed `release/allowlist.csv`, which gives one of three decisions: `publish` (shipped), `rebuild` (a view dbt rebuilds from bronze, not shipped) or `never` (supplier-level or £25k line-level data; listed now for the stage 3 tables). A relation missing from the list stops the build, so every new table gets a decision before it can ship. After writing, the packager scans the output folder: every file must belong to a `publish` relation and match the manifest's sha256, or the build fails and nothing is published.
2. **A release is a folder, built locally, then uploaded by hand.** `uv run python -m uk_yearend_spending.release --tag data-2026-11` writes `data/release/<tag>/` as one flat folder, because GitHub release assets have no folders and bronze file names repeat across tables: `bronze__<table>__<file>.parquet` (copied byte for byte), `warehouse__<table>.parquet` (one file per table) and a `manifest.csv` (file, rows, bytes, sha256). The folder is the upload as it stands. It is built in a temporary folder and renamed into place, and an existing tag is never overwritten, so a tag always means one set of files. Any file over 2 GB stops the build (GitHub's per-asset limit). Seeds ship too: they are small and make the release readable without the repo.
3. **T6 keeps an explicit list of metrics not built yet, and the list can only shrink.** `uv run python -m uk_yearend_spending.kpi_meta` fails when a `meta` K-ID isn't in doc 03, when a catalogue K-ID is neither tagged nor on the not-built list, and when a K-ID is both tagged and still on the list. Building a metric therefore forces its removal from the list (a ratchet).

## Consequences
- `data-2026-11` measured 232 files and 772 MB, the largest `int_oscar_status_resolved` at 183 MB, built in about 4 seconds. Every warehouse table in it matches the live table row for row.
- Adding a dbt model or a bronze table now needs one line in the allowlist, or the release step fails. That is the point: the decision to publish is made by a person, in a reviewed file.
- Publishing the GitHub Release itself (upload and tag) stays a manual step until the CI workflow in chunk 10, and needs a remote, which the repo doesn't have yet. Restoring the last release before a rebuild (ADR 0007 point 3) comes with that workflow.
- T5 checks relation names, not columns. A published table that later gained supplier names (say, £25k parse rejects added to `mart_parse_rejects` in stage 3) would pass it, so stage 3 should add a column check alongside the allowlist. (Added in [ADR 0032](0032-release-column-check-and-asset-limit.md), with a 1,000-asset limit.)
- The packager doesn't check that `dbt build` passed before packaging; the person making the release runs it first.
