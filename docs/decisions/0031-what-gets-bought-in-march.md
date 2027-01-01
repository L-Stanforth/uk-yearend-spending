# 0031. What gets bought in March (K20, K21, K22): the expense categories, the HHI comparison and no supplier names

Date: 28/12/2026. Status: accepted, **figures superseded by [ADR 0041](0041-spend-lines-counted-twice-and-councils.md)** (91 complete department-years and £10.9bn; approved by me on 01/01/2027). Amends doc 03's K20 (the categories), K21 (what March is compared with) and K22 (its grain), and doc 05's page 5 (no supplier table). Keeps [ADR 0007](0007-tagged-data-releases.md) as it stands. Builds on [ADR 0028](0028-spend-lines-in-silver.md) (the £25k lines) and [ADR 0029](0029-recipient-sector.md) (recipient sector). Decided in stage 3, chunk 6. The Consequences use the 01/01/2027 build, with [ADR 0034](0034-known-gaps-in-the-spend-files.md)'s gaps, the stage 3 review's fixes and the changes in [ADR 0035](0035-restoring-cut-supplier-names.md) and [ADR 0036](0036-universities-and-colleges.md); the Context keeps what I measured on 28/12/2026.

## Context
Question 4 asks what gets bought in March. Doc 03 answers it on private and third sector £25k cash with three measures: K20, the March index and contribution by expense category; K21, supplier concentration (HHI) in March against April to February; and K22, the count of payments of £1m or more. I measured them on the real data on 28/12/2026:
- **Expense types aren't shared.** The ten departments use 7,762 different expense types (after lower-casing, collapsing spaces and dropping a leading account code). Some are clear ("pfi unitary charge"). Others are only codes (DfT's "currgrtprisec-p&npis"), or a ledger heading with the detail cut off. A keyword rule gets most of them right, but it also gets some wrong: "road" matched "broadcasting", "rent" matched "current grants", and "civil" sent legal aid to construction.
- **Value is concentrated in a few types.** The types that make up 95% of each department's private-sector value are 798 department × type pairs out of 7,762.
- **Pooled months always look less concentrated.** Doc 03 compares March's HHI with the HHI of April to February pooled. Eleven months pooled hold more suppliers than any single month, so their HHI is lower for that reason alone. On that comparison, March looks more concentrated for 9 of the 10 departments. Compared with the mean of the eleven monthly HHIs (one month against one month), March is less concentrated in 77 of the 99 department-years.
- **Some suppliers net negative.** 349 supplier totals have more credits than payments (−£0.15bn in all). An HHI share can't be negative.
- **Supplier names.** Doc 05 had a top 20 March suppliers table on page 5. ADR 0007 says supplier-level data is never published. Suppliers' names include individuals and sole traders, and leaving them out by rule is never complete.

## Options
For the categories:
1. **Keyword rules only.** Quick, but the mistakes above land in the headline categories.
2. **Review every department × type pair by hand.** 7,762 pairs, most of them worth almost nothing.
3. **Review the pairs that make up 95% of each department's value**, and let rules draft the rest.

For K21:
1. **March against April to February pooled**, as doc 03 says.
2. **March against the mean of the eleven monthly HHIs.**

For supplier names on page 5:
1. **No names.** Page 5 shows categories, counts and HHI.
2. **Amend ADR 0007** to publish a top-N list of organisations (companies only).

## Decision
Categories option 3, K21 option 2, and no supplier names (option 1).
- **Categories.** There are 18 categories plus *other*, in `dim_expense_category` with *unmapped*. `map_expense_type` lists the 799 reviewed pairs (one added by ADR 0036): rules drafted them, and I checked each one. I kept 571 drafts and set 228 by hand. Any other type takes the first matching pattern in `expense_category_rules`, else *unmapped*. `int_expense_category` applies the reviewed list first, then the rules. DuckDB's regular expressions have no lookbehind, so "non-pfi" and "non it" are rewritten before matching. Then the PFI and IT patterns don't pick them up.
- **Coverage test.** `assert_expense_categories_reviewed` fails if any department's reviewed types cover less than 95% of its private-sector value, counted gross. A new release that brings in large new types will fail the build until they're reviewed.
- **K20.** This is K07's index on one category: March over the April to February mean, null when either is ≤ 0, and only with a complete year of files (K23 = 1). Excess is March less the run rate, so it adds up across categories. Contribution is a category's excess over the department's, null unless the department's excess is > 0. Amounts are signed, so credit notes net off. The base is all of the department's private-sector lines, not the matched scope: this is about what's bought, not a comparison with accruals.
- **K21.** March's HHI against the mean of the eleven monthly HHIs, as ΔHHI, null unless every month has one. The pooled HHI is kept as a column, so the page can show why it isn't the comparison. Suppliers are normalised names (ADR 0029). A supplier that nets negative in a month counts as zero, and lines with no name are left out. There's an "all" row that pools the departments with a complete year. K25 sits alongside, as doc 03 asks.
- **K22.** This counts lines of £1m or more, in March and in April to February. It's in `mart_march_detail` by category, rather than by month: page 5 needs March against the monthly average, and the category split is free.
- **No supplier names.** `mart_march_detail` and `mart_concentration` hold categories, counts and HHI only. `int_private_spend_line`, `int_expense_category` and `map_expense_type` are classed *never* in the release allowlist. The expense type text is the departments' own, but the unreviewed types can carry names.
- **All departments.** `mart_march_detail_pooled` pools the department-years with a complete year, per category and FY. Its index counts only the departments where the category's index is defined, as the MetricFlow metric does. It's a separate mart, because the metric would count pooled rows in `mart_march_detail` twice (added in chunk 7).
- **MetricFlow.** K20's index is a ratio of additive parts, so it's a ratio metric (ADR 0020). Contribution, K21 and K22 are precomputed for display.

## Consequences
- The reviewed pairs cover 95.0% to 95.8% of each department's private-sector value. With the rules, 98–99% has a category. *Other* is 7.5% of the value and *unmapped* 1.8%.
- 93 department-years have a complete year (99 before ADR 0034), and 80 of them have a March excess to share out. Over all of them, the March excess on private-sector cash is £11.0bn. Transport services (£1.9bn), construction and capital works (£1.8bn) and IT and digital (£1.1bn) are the largest parts. Research and development has the highest index (2.67), then supplies and inventory (2.20).
- Departments differ. DfT's excess is mostly rail operator payments (transport services 58%), DHSC's is supplies and inventory (44%) and research and development (33%), MoJ's is construction (47%), and HMRC's is IT (58%). DfE's is grants and subsidies (32%), IT (24%) and *other* (22%), and DWP's is spread across IT (24%), health and care services (23%) and facilities and estates (21%). Those two have the vaguest expense types, so their split is the weakest.
- March is less concentrated than a typical month in 73 of 93 department-years: median ΔHHI −88, while against the pooled HHI the median is +14. The extra March spend goes to more suppliers, not to a few large ones. There are more large payments too: 6,116 lines of £1m or more fall in March over those years, against an average of 4,706 for the other months.
- Page 5 loses its supplier table. A category table (March, run rate, index, contribution, large payments) takes its place.
- I approved the category seed (`map_expense_type`) on 28/12/2026, and the result for the finding on 01/01/2027. I approved the result twice before, on earlier figures: on 31/12/2026 (£10.8bn, and 77 of 99), and on 01/01/2027 before ADRs 0035 and 0036 (£10.4bn, and 73 of 93).
- The review is tied to the November 2026 files. A rebuild with new files may fail the coverage test, and then it needs another review round.
- I recomputed MoJ and DfT in plain Python from silver and the seeds: all 359 category rows (K20, K22) and all 20 department-years (K21) matched the marts.
- The new models add about a second to the real `dbt build` (72 s in all), and peak memory stays at 7.8 GB.
