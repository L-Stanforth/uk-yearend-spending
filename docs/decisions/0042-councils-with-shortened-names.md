# 0042. Councils whose names end in BC, DC or another short form

Date: 01/01/2027. Status: accepted (new K25 figures approved by me on 02/01/2027), **amended by [ADR 0043](0043-combined-authorities-with-cut-names.md)** (the combined authorities it lists as still missed). Amends [ADR 0029](0029-recipient-sector.md) (the council name rule). Found while fixing the councils in [ADR 0041](0041-spend-lines-counted-twice-and-councils.md).

## Context
The K19 name rule finds a council by the word "Council" at the end of its name, or "London Borough of" at the start. Some files shorten the ending: "Bradford MBC" (metropolitan borough council), "Ealing LBC" (London borough), "Luton BC" (borough), "Babergh DC" (district), "Wakefield MDC" (metropolitan district) and "Blaenau Gwent CBC" (county borough).

115 names end in one of these six forms, on 7,150 lines worth £8.9bn. Amounts here are net of credit notes, as in `mart_transfers`:

| Ending | Names | Value | Sector before |
|---|---|---|---|
| MBC, LBC | 54 | £6.7bn | unclassified |
| BC, CBC, DC, MDC | 59 | £2.1bn | unclassified |
| BC | 1 | £0.1bn | central government |
| DC | 1 | under £0.1m | already local government |

Most of them match nothing else in the cascade. Milton Keynes BC does, and wrongly: the ONS guide lists the old new town corporation as "Milton Keynes", so the prefix step made the council central government. The cash comparison leaves out payments to central government, so DfT's £115m to the council was missing from it.

## Options
1. **Add the endings to the name rule** (chosen). It's one pattern, it covers a council that turns up in a later file, and it runs before the prefix step, which corrects Milton Keynes.
2. **Spell them out when normalising**, as `CC` becomes COUNTY COUNCIL. That would also join "Bradford MBC" to the council's full name as one supplier. But it changes supplier names everywhere they're used, and no metric needs it: supplier concentration (K21) only counts the private sector.
3. **Add the names to the review seed**, as ADR 0041 did for 15 councils. Those names had no pattern in common. These do.

## Decision
`int_recipient_sector` puts a name ending in ` BC`, ` CBC`, ` DC`, ` LBC`, ` MBC` or ` MDC` in local government and schools.

I read all 115 names and each one is a council in the ONS guide. Five are spelt differently there: "Barnesly", "Dudeley", "Middleborough", "Bath and NE Somerset" and "Rhondda Cynon Taf". So the rule needs no exceptions yet. BC and DC are short, and a later file could bring a company that ends in one. It would go in the review seed, which comes before the name rule.

I left out `UA` (unitary authority), because it's also a Dutch legal form and one supplier has it.

## Consequences
- K25 goes from 0.979 to 0.981 overall, DfE's from 0.963 to 0.969 (0.964 to 0.989 in 2017-18) and DfT's from 0.957 to 0.960. MoJ, HMRC, DWP, Cabinet Office and the Home Office each gain less than 0.001. The other three don't change.
- In `mart_transfers`, £8.8bn moves from unclassified to local government and schools, and £0.1bn from central government. 17,370 suppliers worth £60bn are still unmatched.
- Milton Keynes adds £9m to £15m a year to DfT's matched cash. DfT's K07 and K08 move by less than 0.003 in every year, and its K28 rises by 0.002 or less. No department-year crosses the gate, and no other department's cash comparison changes.
- No figure quoted in ADR 0041 changes. Pooled K07 (1.14) and K08 (1.32) rise by about 0.0001 or less. The March metrics (K20 to K22) only use the private sector, so they're the same.
- Some local bodies still miss the rule, including:
  - nine names with something after the short form, such as "MBC 1" (£1.8m)
  - five combined authorities, under six names that lose the word "Authority" or run it into "Combined" (£1.5bn), because the rule looks for "Combined Authority"
  - three combined county authorities, one of them under two spellings (£374m), for the same reason
  - two BCP Council names with an account or place after them (£110m), and the City of London's Common Council (£47m).
- Two other names are still central government through the same reference, worth £2.1m: a foundation in Milton Keynes, and one that only says "Milton Keynes".
- The unit test covers each ending, a council whose name starts with a central government reference, and a company whose name starts with MBC.
