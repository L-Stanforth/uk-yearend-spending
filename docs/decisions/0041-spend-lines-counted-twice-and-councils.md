# 0041. £25k payments still counted twice, and councils DHSC calls government

Date: 01/01/2027. Status: accepted (new cash and March figures approved by me for the finding on 01/01/2027). Amends [ADR 0038](0038-spend-file-review-fixes.md) (when a file's dates can't be read by its months), [ADR 0028](0028-spend-lines-in-silver.md) (repeats of a line with no date), [ADR 0029](0029-recipient-sector.md) (15 more reviewed names) and [ADR 0034](0034-known-gaps-in-the-spend-files.md) (one more known gap). Changes figures quoted in [ADR 0030](0030-cash-vs-accruals.md) and [ADR 0031](0031-what-gets-bought-in-march.md).

## Context
ADR 0038 left some payments counted twice, and the review of it found two more faults in the £25k lines.

1. **DWP's January 2025 file repeats late December.** 4,056 of its lines (£140.9m) match December on transaction number, supplier and amount. December dates them from the 19th to the 31st; January dates them all 2 January. No other DWP month in 2024-25 matches the month before.
2. **Some files with most dates in their own months are still misread.** ADR 0038 reads a file by its unambiguous dates when fewer than half of its dates fall in its months. DfT's November 2017 file has 89.5% of them there, and every one of its 7,859 unambiguous dates is day first, but 82 ambiguous dates were still read month first. 48 payments (£0.75m) were counted in August and again in November. Three IOPC files did the same to four payments (£0.13m).
3. **A line with no date never matched its repeat.** One IOPC credit (−£33,228) has the date 00/01/1900 in eight files and 22/01/2024 in four, so it counted nine times. DfT's June 2016 file lists 155 British Transport Police lines with no date, and 73 of them (£0.73m) come back in the August to November files with one. None of that file's 714 dated police lines comes back, so these look like invoices listed before they were paid.
4. **Councils classed as government.** When nothing else in the K19 cascade names a supplier, it takes DHSC's supplier type, and DHSC types councils as government. The name rules miss a council whose name is written backwards ("York Council City of"), ends in "Unitary Authority" or "UA", or has a note after it. 15 names (£826m, £820m of it DHSC's) were central government, or other public sector for Poole, when they're local government. The cash comparison leaves out payments to central government, so almost all of this was missing from it.

## Options considered
For DWP:
- **Mark January 2025 as a known gap** (chosen), as ADR 0038 did for HMCTS's April 2018 file.
- **Leave out the 4,056 copies and keep the month.** January would then be £166.8m, against £331.3m in December and £239.6m in February. I can't tell whether the copies were added to January's payments or replaced some of them. It would move DWP's 2024-25 K07 from 1.08 to 1.14 on a month I don't trust.

For the date threshold, I looked at every file where the two ways of reading a date disagree. Five have 77% to 92% of their unambiguous dates in their own months, and the rest have over 98%. 95% falls in that gap. Of the 90 lines it moves, 56 have the same payment in another file on the new date. 100% would move 23 more lines, and only two of those have another file to back them up.

For the undated lines:
- **Match on transaction number, supplier and amount, whatever date the later file gives** (chosen).
- **Correct 00/01/1900 by hand.** It fixes the IOPC credit, but not DfT's 73.

An undated line with no transaction number still never matches, as the same supplier and amount can be next month's rent.

For the councils, I added rows to `supplier_sector_review`, as in ADR 0038. Each is in the ONS guide under its usual name.

## Decision
1. `spend25k_known_gaps` has DWP January 2025 as missing payments.
2. `stg_spend_line` reads a file by its unambiguous dates when fewer than 95% of them fall in its months (±31 days), not 50%.
3. `int_spend_line` labels a line with no date *in a later file* when a later file of the department has its transaction number, supplier and amount.
4. `supplier_sector_review` has 15 more rows, all local government and schools.

## Consequences
- 6,223 lines are left out as repeats, not 6,090, and the lines that count add up to £1.3m less. All 52 payments from point 2 and all 74 from point 3 now count once.
- Two DfT payments (£5,710) still count twice: the October 2017 file misreads them, and 99.9% of its dates fall in its months.
- DWP 2024-25 leaves the comparable years and the complete years.
- DHSC's K07 falls from 2.16 to 2.10 in 2024-25, from 0.60 to 0.59 in 2022-23 and from 0.71 to 0.70 in 2025-26. Its K28 rises by up to 0.022. No department-year crosses the gate.
- New figures, approved by me for the finding on 01/01/2027:
  - Cash vs accruals (ADR 0030): 57 of the 101 department-years with matched cash are comparable (58 before). The accruals March index is higher than the cash March index in 45 of 54, and April cash is above the run rate in 43 of 56. Medians: K07 1.25, K08 1.23, K30 1.49 (without the COVID years 1.20, 1.25 and 1.46). Pooled: K07 1.14, K08 1.32, K30 1.26.
  - What gets bought in March (ADR 0031): 91 complete department-years, 78 of them with a March excess to share out; the March excess on private-sector cash is still £10.9bn. Transport services (£1.9bn), construction (£1.8bn) and IT (£1.1bn) are still the largest parts, and research and development (2.67) and supplies and inventory (2.20) the highest indices. March is less concentrated in 71 of 91 department-years (median ΔHHI −88). 5,998 lines of £1m or more fall in March, against 4,603 on average in the other months.
- The dbt unit tests cover the date threshold and the undated repeat. The two seed changes have no test.
