# 0046. Central police bodies the files spell another way

Date: 02/01/2027. Status: accepted (new K07, K08, K28 and K25 figures approved by me on 02/01/2027). Amends [ADR 0029](0029-recipient-sector.md) (the review seed) and [ADR 0045](0045-police-forces-and-commissioners.md), which listed these names as still unclassified.

## Context
Most police bodies are local government, and ADR 0045 dealt with those. The ONS guide has a few in central government, and the £25k files spell some of them differently from the guide. Seven of those names were unclassified. So was the Police Digital Service, which is local. Together they have 455 lines worth £110.9m. Amounts here are net of credit notes, as in `mart_transfers`:

| Body in the ONS guide | Names in the files | Lines | Value |
|---|---|---|---|
| Independent Police Complaints Commission | 1, with "Commission" misspelt | 11 | £59.0m |
| British Transport Police Authority | 4, such as British Transport Police | 84 | £26.9m |
| Scottish Policing Authority, and Police Service of Scotland | 2, Scottish Police Authority and Police Scotland | 286 | £13.4m |
| Police ICT Company | 1, Police Digital Service | 74 | £11.6m |

This change can move the cash figures, which ADRs 0043 to 0045 didn't. Matched cash leaves out payments to central government ([ADR 0030](0030-cash-vs-accruals.md)), because OSCAR records those as the recipient's own spending. It was still counting these. OSCAR has the British Transport Police Authority in DfT's group and the Independent Police Complaints Commission in the Home Office's, so their grants were in the cash but not in the accruals.

## Options
1. **Add the eight names to the review seed** (chosen). They are fixed names, and the review comes first in the cascade.
2. **Add a pattern for central police bodies to the name rule.** It would cover the next misspelling. But "British Transport Police" also starts the name of the force's staff federation, and the rule has no central government class today. That's a new branch for four bodies.

## Decision
`supplier_sector_review` has eight more rows. I read the lines behind each name first. Seven are central government:
- **Independent Police Complaints Commission**, misspelt. The Home Office paid it a grant every month from April 2016 to January 2017. From February 2017 the same grant goes to the Independent Office for Police Conduct, which replaced it.
- **British Transport Police**, on its own, with "Grant" after it, and as "B T Police" with a supplier number. DfT uses these names for the authority's grant in aid, and all but one of its lines have the authority's postcode. No other UK force has those initials.
- **Scottish Police Authority** and **Police Scotland.** The guide calls them the Scottish Policing Authority and the Police Service of Scotland.

One is local government and schools:
- **Police Digital Service.** Companies House has it as the same company as the Police ICT Company (08113293), renamed in February 2021. The ONS guide still has the old name, in local government. The guide doesn't mention the new one, so a later edition could move it.

## Consequences
- K25 rises by 0.00003 overall and is still 0.982. The Home Office's goes from 0.985 to 0.986 (0.987 to 0.992 in 2016-17). HMRC's rises by 0.0004, the Cabinet Office's and DfT's by 0.0001, and MoJ's by less. The other five don't change.
- In `mart_transfers`, £99.3m moves from unclassified to central government and £11.6m to local government and schools. 17,210 suppliers worth £57.0bn are still unmatched.
- Matched cash falls by £99.2m. £59.8m of that is the Home Office's 2016-17, which isn't comparable anyway because its March 2017 is a known gap ([ADR 0034](0034-known-gaps-in-the-spend-files.md)).
- No department-year crosses the gate, so 57 are still comparable. 23 of them move, by up to 0.014 on K07, 0.0014 on K08 and 0.0018 on K28. These change at two decimals:

| Department-year | Metric | Before | After |
|---|---|---|---|
| Cabinet Office 2021-22 | K07 | 1.65 | 1.63 |
| DfT 2021-22 | K07 | 1.53 | 1.52 |
| HMRC 2018-19 | K08 | 1.27 | 1.26 |
| HMRC 2024-25 | K08 | 1.15 | 1.14 |
| HMRC 2022-23 | K28 | 0.71 | 0.70 |

- No cash figure quoted in [ADR 0041](0041-spend-lines-counted-twice-and-councils.md) changes. Pooled K07 is still 1.14 and pooled K08 1.32, and the medians are still 1.25 and 1.23.
- K20 to K22 only use the private sector, so they don't change. Nor does K26.
- OSCAR doesn't have the Scottish police in any department's group, so HMRC's rent and service charges to them leave the cash side but stay in HMRC's accruals. ADR 0030 accepts that for every payment between groups. It takes 0.0005 or less off HMRC's K28.
- A few public bodies with police in their names are still unclassified: National Counter Terrorism Policing HQ (£0.5m), the Royal Military Police (£0.4m) and one spelling of the National Police Chiefs' Council (£0.2m).
- The eight seed rows have no test, like the seed rows in ADRs 0041, 0043 and 0045. A new misspelling would be unclassified until someone reviews it.
