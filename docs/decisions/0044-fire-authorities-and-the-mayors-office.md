# 0044. Fire authorities and the Mayor's Office for Policing and Crime

Date: 02/01/2027. Status: accepted (new K25 figures approved by me on 02/01/2027), **amended by [ADR 0045](0045-police-forces-and-commissioners.md)** (the police and cut fire names it lists as still missed). Amends [ADR 0029](0029-recipient-sector.md) (the name rule) and [ADR 0043](0043-combined-authorities-with-cut-names.md), which listed these names as still missed.

## Context
The K19 name rule finds a fire authority by the exact words "Fire and Rescue", and the Mayor's Office by "Policing and Crime". 17 names say it another way and were unclassified, on 307 lines worth £368.3m. Amounts here are net of credit notes, as in `mart_transfers`:

| Name | Names | Value | Example |
|---|---|---|---|
| has "Fire Authority" | 11 | £189.3m | Cheshire Fire Authority |
| has it misspelt | 1 | £37.8m | Cleveland Fire Authortiy |
| has "Fire Rescue Authority" | 1 | £0.1m | Essex Police Fire Crime Commissioner Fire Rescue Authority |
| has "Fire and Emergency Plan Auth" | 1 | under £0.1m | London Fire and Emergency Plan Auth |
| Mayor's Office without "Policing and Crime" | 3 | £141.0m | Mayors Office for Policing Crime |

The ONS guide has fire and rescue authorities, the London Fire and Emergency Planning Authority and the Mayor's Office for Policing and Crime in local government. The Home Office paid £226.2m of the fire money, and MoJ £140.8m of the Mayor's Office money.

## Options
1. **Widen the name rule** (chosen). It covers an authority that turns up in a later file, and one pattern takes all 14 fire names.
2. **Add the 17 names to the review seed.** Most of them share two words, so the seed would be 17 rows doing one pattern's job.
3. **Look for "Fire" on its own.** It's shorter, but 30 private companies have the word in their names, and most sell alarms, training or fire protection.

## Decision
In `int_recipient_sector`, the name rule also looks for:
- "Fire Authority", with "Rescue" or "and Emergency Plan" allowed in the middle. "Authority" can be misspelt as Cleveland's is, or cut to "Auth" at the end of the name.
- "Mayors Office for Pol" or "Mayor S Office for Pol", as normalising turns the apostrophe into a space.

I read all 20 names the new patterns match. 17 change sector, all from unclassified. The other three are spellings of the Mayor's Office that were already local government. No private company matches.

The Scottish Fire and Rescue Service is still central government, because an exact match to the ONS guide comes before the name rule. The guide also has the Fire Authority for Northern Ireland as central government. It isn't in the files today, but another spelling of its name would come out as local government. It would go in the review seed, which comes first.

## Consequences
- K25 rises by 0.0001 overall and is still 0.982. The Home Office's goes from 0.981 to 0.985 (0.981 to 0.987 in 2018-19) and MoJ's from 0.911 to 0.913. DfT's, DfE's and DWP's rise by about 0.000001, and the other five departments' don't change.
- In `mart_transfers`, £368.3m moves from unclassified to local government and schools. 17,341 suppliers worth £57.5bn are still unmatched.
- K07, K08 and K28 don't change, because matched cash already counted these lines. K20 to K22 only use the private sector, so they don't change either. Nor does K26.
- Some local bodies still miss the rule:
  - more than 100 police names (£0.4bn), such as "PCC for Kent" with a reference number after it, "Thames Valley Police Authority" and "West Midlands Police", because the rule looks for "PCC" at the end or "Police and Crime Commissioner" in full
  - London Fire and EPA (£5.8m), and three fire names cut before "Authority" or "Rescue" (£0.2m)
  - the BCP Council and City of London names in [ADR 0042](0042-councils-with-shortened-names.md).
- The unit test covers each form of the name, and two companies whose names start like a fire authority's.
