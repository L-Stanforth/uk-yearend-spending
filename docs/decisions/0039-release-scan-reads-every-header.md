# 0039. The release scan refuses £25k supplier and line-level headers as published, at every level of a file's schema

Date: 01/01/2027. Status: accepted. Amends [ADR 0032](0032-release-column-check-and-asset-limit.md) (how the scan matches a column). Keeps [ADR 0007](0007-tagged-data-releases.md) as it stands. Decided in the Phase 3 code review, findings 3.1 and 3.2 in [phase-3-code-review.md](../reviews/phase-3-code-review.md).

## Context
ADR 0032's scan refuses a file with a supplier or line-level column, matched whole against `LINE_LEVEL_COLUMNS` or by prefix. Those are silver's names (`supplier`, `transaction_number`). Bronze keeps each £25k file's own headers, tidied but with their spaces (`supplier name`, `transaction no`, `postcode`), so 257 of the 2,726 bronze £25k files had no column the scan knew. The allowlist keeps `spend_line_raw` out, so nothing leaked, but the scan is there for when the allowlist is wrong.

The scan also read only the innermost fields of a file's schema. A list or map column (`supplier` as a list of strings) shows its own name only on the parent, so it passed.

## Options considered
- **Match every alias in `spend25k_header_aliases`** (chosen). The seed is already the list of every header a £25k file uses for each column, and ADR 0032's test already checks the scan against its canonical names. Names are compared with spaces, punctuation and digits as underscores, as bronze names a file's second `postcode` column `postcode 2`.
- **A longer hand-kept list.** It would drift from the seed the next time a department invents a header.
- **Refuse any column containing "supplier" or "transaction".** Too broad: `suppliers_march` is a count on page 5.

One alias is published data: the ONS guide's `name` column, in `reference_pscg_raw`, is an organisation's name. `name` is also one department's header for the supplier, so it's the one alias the scan lets through (`PUBLIC_25K_ALIASES`). A £25k file with that header is still refused by its other columns.

## Decision
1. The scan refuses a column whose normalised name is a line-level column, an alias of one in the header seed (less `PUBLIC_25K_ALIASES`), or starts with `supplier_`, `payee` or `invoice`.
2. It reads every level of the schema, so a list, map or struct column is checked by its own name.

## Consequences
- All 2,726 bronze £25k files are refused; `data-2026-11-r3` still passes.
- A new alias added to the seed is refused from then on, with no change to the scan. A test fails if an alias passes that isn't in `PUBLIC_25K_ALIASES`.
- The scan still goes by name. A header the seed doesn't list (`cleansed supplier`, in three files) or the raw text in `spend_reject` would pass on its own, so the allowlist stays the first guard.
- Tests cover spaced and mixed-case headers in a bronze file, a header that only matches once normalised, and list and map columns. Undoing any part of the change fails a test.
