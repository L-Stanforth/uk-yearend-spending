# 0035. Supplier names DHSC's files cut at 20 characters are restored

Date: 01/01/2027. Status: accepted. Amends [ADR 0028](0028-spend-lines-in-silver.md) (the supplier name in silver) and [ADR 0034](0034-known-gaps-in-the-spend-files.md) (why DHSC's January 2022 looked thin).

## Context
Five DHSC files (January 2022, and February to May 2023) cut supplier names at 20 characters. I found it while working out which sector universities belong in: "CAMBRIDGE UNIVERSITY" in those files is two suppliers, and the postcodes show most of the money went to the hospital trust.
- **It's only these five.** 66% to 73% of their different names have exactly 20 characters. In every other £25k file with 30 names or more, no single length has more than 20%.
- **It moved money between sectors.** "BIRMINGHAM CITY COUN" matches no council rule, so K19 fell back on DHSC's own supplier type, `govn`, which is central government. That put £1.6bn of council payments and £2.2bn of NHS payments in the wrong sector.
- **It changed published figures.** The cash comparison counts councils and leaves out central government. DHSC pays council grants in quarterly batches, and January 2022 showed £393m against £1,242m in January 2023. K08 for 2022-23 uses April 2023, one of the five months, and read 0.48.

## Options
1. **List the cut names in the review seed.** That's 623 names, and a name like "CAMBRIDGE UNIVERSITY" stands for two suppliers.
2. **Treat the five months as known gaps** (ADR 0034). Nothing is missing, so this would drop good data.
3. **Restore the names from DHSC's other files** (chosen), using the postcode.

## Decision
`int_restored_supplier` finds the cut files by rule: ten names or more, over half of them exactly 20 characters. It gives each line in them the department's full name that begins with the cut one. A name at the same postcode comes first, then the most common. `int_spend_line` takes the name from there, and `stg_spend_line` keeps it as published.

A name with no longer match stays as it is. Those are mostly complete names that happen to have 20 characters, such as Essex County Council.

## Consequences
- 6,740 lines get their full name. No line is added, dropped or changed in value.
- DHSC's January 2022 is now £1,240m, in line with the Januaries after it. K08 for 2022-23 goes from 0.48 to 1.86 and K07 from 0.40 to 0.60, including [ADR 0036](0036-universities-and-colleges.md)'s changes.
- DHSC 2021-22 is now comparable, but only just: K28 is 0.501 against the 0.5 gate. Its K07 is 0.27 and its K08 0.87.
- Four rows in the review seed were cut names and now match nothing. I replaced them with the four suppliers that took their places in DHSC's top 50.
- I rebuilt K07 and K08 for DHSC's five comparable years in plain Python from the published names and postcodes. All ten matched the mart to four decimal places.
- If DHSC publishes another cut file, the rule picks it up. Another department cutting at a different length would need a change here.
