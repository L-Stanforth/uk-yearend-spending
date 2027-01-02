# 0043. Combined authorities whose names are cut short

Date: 02/01/2027. Status: accepted (new K25 figures approved by me on 02/01/2027), **amended by [ADR 0044](0044-fire-authorities-and-the-mayors-office.md)** (the fire authorities and Mayor's Office names it lists as still missed). Amends [ADR 0029](0029-recipient-sector.md) (the name rule and the review seed) and [ADR 0042](0042-councils-with-shortened-names.md), which listed these names as still missed.

## Context
The K19 name rule finds a combined authority by the exact words "Combined Authority". Some files cut the name short or lose a space, and combined county authorities have a word in between. 12 names for nine authorities were unclassified, on 450 lines worth £2.4bn. Amounts here are net of credit notes, as in `mart_transfers`:

| Name | Names | Value | Example |
|---|---|---|---|
| ends in "Combined" or "CombinedAuthority" | 6 | £1.5bn | West of England Combined |
| has "Combined County", or ends in "Combined Count" | 4 | £0.4bn | Greater Lincolnshire Combined Count |
| stops before "Combined" | 2 | £0.5bn | South Yorkshire Mayoral |

Two of the names are DfE's, worth £0.2bn. The rest are DfT's.

## Options
1. **Widen the name rule for the first two groups, and review the third** (chosen). The pattern covers an authority that turns up in a later file, as the new combined county authorities did in 2025. Nothing in "Cambridgeshire and Peterborough" says what kind of body it is, so a pattern for the third group would only be the two names.
2. **Add all 12 to the review seed.** It's the safest for today's files, but the next authority would be unclassified until someone noticed.
3. **Restore the full names in silver**, as [ADR 0035](0035-restoring-cut-supplier-names.md) did for DHSC. That changes supplier names everywhere they're used, and no metric needs it: supplier concentration (K21) only counts the private sector.

## Decision
1. In `int_recipient_sector`, the name rule looks for "Combined" followed by "Authority" (with or without the space), by "County", by "Count" at the end of the name, or by nothing. All of these are local government and schools.
2. `supplier_sector_review` has two more rows, both local government and schools:
   - **South Yorkshire Mayoral.** Every line has the address of the South Yorkshire Mayoral Combined Authority, and some descriptions give its full name.
   - **Cambridgeshire and Peterborough.** DfT's road grants went to the county and city councils in 2016-17 and to this name from 2017-18, when the combined authority started. Some descriptions give its full name, and since December 2022 the address has been the authority's. Six lines have a postcode from another part of the country. Those postcodes sit beside unrelated suppliers in the same files, so they look like a fault in the files.

I read every name the new pattern matches. Ten change sector, all from unclassified. An eleventh, "Liverpool City Region Combined", was already local government. "North Staffordshire Combined Healthcare NHS Trust" is still NHS, and schools and fire authorities with "Combined" in their names don't change.

A name that ends in "Combined" could be something else cut short, such as a combined court, which is central government. None is today. One would go in the review seed, which comes before the name rule.

## Consequences
- K25 goes from 0.981 to 0.982 overall and DfT's from 0.960 to 0.966 (0.962 to 0.979 in 2025-26). DfE's rises by 0.0002, and the other eight departments' don't change.
- In `mart_transfers`, £2.4bn moves from unclassified to local government and schools. 17,358 suppliers worth £58bn are still unmatched.
- K07, K08 and K28 don't change. Matched cash only leaves out payments to central government and the NHS, so it already counted these lines. K20 to K22 only use the private sector, so they don't change either. Nor does K26.
- Some local bodies still miss the rule:
  - fire authorities without the words "Fire and Rescue" (14 names, £227m), including Lancashire's combined fire authority
  - the Mayor's Office for Policing and Crime (three names, £141m)
  - the BCP Council and City of London names in ADR 0042.
- The unit test covers the four forms of the name, and two companies whose names start with "Combined". The two seed rows have no test.
