# 0032. The release scan checks columns and the asset count, and the load manifest ships as one file

Date: 31/12/2026. Status: accepted, **column matching amended by [ADR 0039](0039-release-scan-reads-every-header.md)** (every alias of a line-level column in the header seed but `name`, at every level of the schema). Amends [ADR 0017](0017-release-packaging-and-kpi-check.md) (what the scan checks, and bronze copied byte for byte). Keeps [ADR 0007](0007-tagged-data-releases.md) as it stands. Decided in stage 3, chunk 8.

## Context
ADR 0017 left two gaps for stage 3 to close, and building `data-2026-11-r3` found a third:
- **T5 checks names, not columns.** The allowlist decides which tables ship. A table marked `publish` that later gained a supplier column would pass, because the scan only checks that each file belongs to a `publish` table and matches its sha256. The allowlist is a person's decision, made once; nothing checked it again as models changed.
- **What a supplier column looks like.** The £25k files' headers map to 14 canonical columns (`spend25k_header_aliases`). Eleven only exist in supplier or line-level data (`supplier`, `supplier_postcode`, `transaction_number`, `description`, `expense_type` and so on), and silver derives more from them (`supplier_norm`, `expense_type_norm`). Three are generic and appear in OSCAR or reference tables too: `amount`, `entity` and `department_family`. I listed every column in the r3 build (488 distinct names across all files): none of the eleven appears, and the only `supplier…` names are counts (`suppliers_march`, `suppliers_top`). OSCAR's own `ROW_DESCRIPTION` is a budget row label, not a payment description.
- **GitHub allows 1,000 assets per release.** Its docs say "Up to 1000 release assets may be associated with a single release". ADR 0017 copies each bronze file byte for byte, and `source_file`, the load manifest, is one Parquet file per loaded file. Stage 3 loaded 2,726 £25k files and took the manifest to 2,799 rows, so the first r3 build had 2,992 files and could not have been uploaded. The whole table is 2,799 rows and 11 MB on disk.

## Options
For the column check:
1. **Leave it to the allowlist.** No code, but the gap ADR 0017 named stays open.
2. **An allowlist of columns.** Every published column listed by hand: 488 names, and every new mart column needs a line. Safest, but the list would be maintained by habit, not read.
3. **A denylist of supplier and line columns, checked on every file.** Small, tied to the £25k headers, and a guard test fails if the header seed gains a column that is neither refused nor known to be generic.

For the asset limit:
1. **Pack `source_file` as one file.** One row per loaded file, keyed by `file_id`; every other bronze file still ships byte for byte.
2. **Pack every bronze folder as one file.** A simpler rule, but OSCAR I alone would be one 445 MB file that grows each year towards GitHub's 2 GiB limit.
3. **Leave `source_file` out of the release.** Fewer files, but a release could no longer say which source file each OSCAR row came from.

## Decision
1. **The scan refuses supplier and line-level columns (option 3).** `check_release` reads each written file's column names and fails the build if any matches `LINE_LEVEL_COLUMNS` (the eleven £25k columns plus `supplier_norm` and `expense_type_norm`) or starts with `supplier_`, `payee` or `invoice`, compared whole and ignoring case. It runs inside the existing scan, before the folder is renamed into place, so a refused build leaves no release. `amount`, `entity` and `department_family` are not refused; a test lists them, and fails if the header seed gains any other column the check doesn't refuse.
2. **The scan refuses more than 1,000 files** (`MAX_ASSETS`), as it already refuses a file over 2 GB.
3. **`source_file` ships as one file (option 1).** `bronze__source_file.parquet` holds every row of the folder (`ONE_FILE_BRONZE`); other bronze folders keep one asset per file.

## Consequences
- `data-2026-11-r3` measures 195 files and 777 MB (largest 185 MB, `int_oscar_status_resolved`), built in about 5 seconds. It is the first release with the stage 3 marts and the missing-R13 fix (abb5d26). The first two r3 builds were never uploaded, so I rebuilt it under the same tag each time, the second time for ADR 0034 and the stage 3 review's fixes; ADR 0026's rule that tags are immutable is about uploaded releases.
- The check catches columns by name. A supplier name stored under an innocent column name (say, a `label` column in a new mart) would pass; the allowlist decision and review are still the first guard, and the check is the second.
- Restoring bronze from a release (ADR 0007 point 3, still to build) must split `bronze__source_file.parquet` back into one file per `file_id`, or read it as it is.
- Mutation testing: removing the check, the case-folding, the prefix rule or any of the tested names each fails a test.
