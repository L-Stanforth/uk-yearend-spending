# 0045. Police forces, and commissioners under short names

Date: 02/01/2027. Status: accepted (new K25 figures approved by me on 02/01/2027), **amended by [ADR 0046](0046-central-police-bodies.md)** (the central police bodies and the Police Digital Service it lists as still unclassified). Amends [ADR 0029](0029-recipient-sector.md) (the name rule and the review seed) and [ADR 0044](0044-fire-authorities-and-the-mayors-office.md), which listed these names as still missed.

## Context
The K19 name rule finds a police body by "Police and Crime Commissioner" in full, by "PCC" at the end of the name, or by "Policing and Crime", "Constabulary" or "Chief Constable". 120 police names say it another way, and three fire names are cut short or abbreviated. All 123 were unclassified, on 1,289 lines worth £393.9m. Amounts here are net of credit notes, as in `mart_transfers`:

| Name | Names | Value | Example |
|---|---|---|---|
| starts with "PCC for" or "OPCC" | 59 | £107.9m | PCC for Cambridgeshire |
| has "Police and Crime" cut short, misspelt or reworded | 10 | £48.3m | Police and Crime Comm for Hampshire |
| is a force or its police authority | 49 | £206.4m | West Midlands Police |
| nothing a pattern could use | 5 | £31.3m | PCC Devon and Cornwall |

42 of the "PCC for" names are MoJ's grants in 2016-17, which have a different reference number after each commissioner's name.

The ONS guide has police and crime commissioners, police authorities and the police forces of England and Wales in local government. It has the British Transport Police Authority, the Police Service of Northern Ireland and the Scottish police bodies in central government. MoJ paid £323.9m of the money, DfT £50.2m (mostly through the British Transport Police) and the Home Office £11.0m.

## Options
1. **Widen the name rule with a list of the forces, and review the five odd names** (chosen). The ONS class is a fixed set of 43 forces, so the list doesn't need to grow.
2. **Match any name ending in "Police" or "Police Authority", and list the exceptions.** It's a shorter pattern, but six names in the files would already be wrong, from the Ministry of Defence Police to the Port of Liverpool Police. The next overseas force would come out as local government, and nobody would notice.
3. **Add all 123 names to the review seed.** It's the safest for today's files, but a third of the rows would be one year's reference numbers, and the next spelling would be unclassified again.

## Decision
1. In `int_recipient_sector`, the name rule also looks for:
   - "PCC for" or "OPCC" at the start of the name.
   - "Police and Crime" or "Police, Fire and Crime", even when it's cut to "Police and Cri". This replaces the pattern for "Commissioner" in full. It also takes "Police, Crime and", for a police, crime and victims' commissioner.
   - one of the forces of England and Wales, followed by "Police" and then nothing, "Authority", "Service", or a unit or headquarters. The pattern takes any county ending in "shire" rather than listing them. The City of London Police isn't in the list because it matches the ONS guide exactly.
2. `supplier_sector_review` has five more rows, all local government and schools:
   - **PCC Devon and Cornwall.** MoJ's descriptions say the payments are grants to police and crime commissioners. "PCC" at the start isn't enough for a pattern, because "PCC Election Claims" isn't a commissioner.
   - **SSCL MPS Police Service.** This is the Metropolitan Police Service, paid through its shared services company. MoJ's lines include the use of its police cells.
   - **London Fire and EPA.** The London Fire and Emergency Planning Authority.
   - **Kent and Medway Towns Fire** and **Mid and West Wales Fire and.** Both are cut short in DfT's files, and the postcode is the fire service's headquarters.

ADR 0044 counted three cut fire names. The third is "Police Fire and Crime Commissioner F", which the new pattern takes.

I read all 118 names the new patterns match, and every one was unclassified. Nothing that was already classified changes sector. No overseas or Crown dependency force, federation, charity or company matches.

## Consequences
- K25 rises by 0.0001 overall and is still 0.982. MoJ's goes from 0.913 to 0.919, and its lowest year, 2016-17, from 0.851 to 0.860. The Home Office's, the Cabinet Office's and DfT's rise by 0.0001 to 0.0002, and HMRC's, MoD's, DfE's and DWP's by less. DHSC's and HM Treasury's don't change.
- In `mart_transfers`, £393.9m moves from unclassified to local government and schools. 17,218 suppliers worth £57.1bn are still unmatched.
- K07, K08 and K28 don't change, because matched cash already counted these lines. K20 to K22 only use the private sector, so they don't change either. Nor does K26.
- "PCC" can also be a parochial church council. One, worth £3,500, already comes out as local government because its name ends in "PCC". Another called "PCC for" a parish would do the same, and would go in the review seed, which comes first.
- Some public bodies are still unclassified:
  - the British Transport Police (£26.9m), the Scottish Police Authority and Police Scotland (£13.4m), and the Independent Police Complaints Commission with "Commission" misspelt (£59.0m). These are central government, so classifying them would take them out of matched cash and could move K07, K08 and K28. That needs its own change.
  - the Police Digital Service (£11.6m), which was the Police ICT Company until 2021. The ONS guide has the old name in local government.
  - National Counter Terrorism Policing HQ (£0.5m), and one spelling of the National Police Chiefs' Council (£0.2m)
  - the BCP Council and City of London names in [ADR 0042](0042-councils-with-shortened-names.md).
- The unit test covers each form of the name and six names that mustn't match. It only tries two of the listed areas, so I checked the list against the 43 forces separately. The five seed rows have no test.
