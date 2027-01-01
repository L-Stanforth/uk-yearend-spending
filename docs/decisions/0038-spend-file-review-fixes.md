# 0038. Year-to-date dates, DfE's reworded transfer, a re-dated file, and companies and charities in the public sector

Date: 01/01/2027. Status: accepted (new cash and March figures approved by me for the finding on 01/01/2027), **amended by [ADR 0041](0041-spend-lines-counted-twice-and-councils.md)** (the date threshold is 95%, not half; the payments still counted twice; new figures). Amends [ADR 0028](0028-spend-lines-in-silver.md) (how a file's date order is read, and DfE's internal transfer), [ADR 0029](0029-recipient-sector.md) (exact matches on a GOV.UK abbreviation) and [ADR 0034](0034-known-gaps-in-the-spend-files.md) (one more known gap). Changes figures quoted in [ADR 0030](0030-cash-vs-accruals.md) and [ADR 0031](0031-what-gets-bought-in-march.md). Decided in the Phase 3 code review, findings 2.1 to 2.6 in [phase-3-code-review.md](../reviews/phase-3-code-review.md).

## Context
The code review found five ways the £25k lines were wrong, and one where a label was.

1. **Year-to-date files read dates in the wrong order.** ADR 0028 reads an ambiguous date (11/07/2024) by the file's own months first, then by its majority order. The IOPC's files repeat the year so far, so most of their dates fall outside the file's months, and the one reading that happens to fall inside wins: 11/07/2024 is 7 November in the November file and 11 July in the earlier ones. The two readings don't match as a repeat, so 90 payments (£5.9m) were counted twice.
2. **DfE reworded its funding-agency transfer.** The rule matched "including funding payment to education". From January 2021 DfE writes "including any funding payment…", and from August 2021 "may include any…", so April to December 2020 was left out and January to March 2021 counted. The amounts changed at a different point. They were about £5.1bn a month to March 2020, then £640m in all from April to December 2020, £1.95bn from January to July 2021 (£1.46bn of it in March 2021) and £1.9bn over the 44 months from August 2021, with £0.4bn to £0.5bn each July from 2020 to 2024. So the amounts don't mark August 2021: the wording does, as the row then only "may include" the agency's funding.
3. **HMCTS's April 2018 file is its March file with new dates.** All 496 lines match March on transaction number, supplier, amount and day of the month, both total £101,859,849.44, and 281 of the April dates fall on a weekend, where March, May and June have none.
4. **Companies took a public body's initials.** Step 3 of the K19 cascade matches a supplier's normalised name exactly against the GOV.UK list, abbreviations included. Normalising drops brackets and legal forms, so a company whose name shrinks to three or four letters became the public body with those initials: 141 lines, £10.1m, rent and service charges to landlords and software from a reseller among them.
5. **Charities and public bodies named a council became local government.** The name rule ` COUNCIL$` catches refugee charities, a medical regulator, a mediation body, a training provider and a rail passenger watchdog. I read all 372 names it catches.
6. **Two real MoD payments are labelled total rows.** They're undated and each is over 5% of their file, which is the total row rule.

## Options considered
For the dates:
- **Read a year-to-date file by its unambiguous dates** (chosen). Where most of a file's single-reading dates fall outside its own months, the file's months can't tell an ambiguous date's order, so its dates that only read one way settle it. 32 of the IOPC's files and three of MoJ's qualify, and only IOPC lines move: 220 in 29 files.
- **Read every file by its unambiguous dates.** Tried first. It also moved 422 MoJ lines and 104 DfT lines, and got MoJ's wrong: the prison service's June 2025 file mixes the two orders, but its unambiguous dates only show one, so 2 June became 6 February, or nothing.
- **Match repeats on the date as written rather than the date read.** That stops the double count but leaves both dates wrong in the months.

For DfE, it's my call on what the row is. I leave it out to July 2021, as the transfer, and keep it from August 2021, as payments. The rule is "including … funding payment to education", which the August 2021 wording doesn't have.

For the abbreviations, a match on initials only counts when no spelling of the name has a legal form. A company then reaches step 7 (company form). Three names also have a spelling without a legal form (about £0.1m each); they go with the company, as a name is classified once.

For the councils, I added what isn't a council to `supplier_sector_review`, the hand-checked seed, rather than changing the rule. A regex can't tell a refugee council from a borough council. 19 charities and membership bodies are private and third sector: none is in the ONS guide or the GOV.UK list. Three are central government: the Rail Passenger Council (now Transport Focus), the Scottish Funding Council and the Natural Environment Research Council, each in the ONS guide under its full name. I left seven I couldn't be sure of: the British-Irish Council, East Midlands Councils (a body of councils), the police and fire chiefs' councils, two regional learning and skills councils (the guide puts local LSCs in local government) and one name I can't identify.

For the MoD rows, a supplier and a transaction number aren't enough to tell a payment from a total: MoJ's control rows put labels such as "Post-consolidation" in the supplier column and a row count in the transaction number (£1.9bn of them). Telling them apart needs the neighbouring transaction numbers. Neither MoD payment has a month either way, so no KPI changes. I left them.

## Decision
1. `stg_spend_line` reads a file in the order most of its single-reading dates show when fewer than half of them fall in its months (±31 days). Other files keep ADR 0028's rule.
2. `int_spend_line`'s internal transfer matches `including … funding payment to education`.
3. `spend25k_known_gaps` has MoJ April 2018 as missing payments.
4. `int_recipient_sector` skips a GOV.UK abbreviation match for a name with a legal form.
5. `supplier_sector_review` has 23 more rows: the bodies above, and the British Computer Society, whose initials are also the Boundary Commission for Scotland's and whose name has no legal form.

## Consequences
- 220 IOPC lines take a new date, and 86 of the 90 double counts go. Four payments (£0.13m) stay in two months. Every file writes their dates day first, but most dates in the March 2023, April 2023 and March 2025 files fall in the file's own months, so those files keep ADR 0028's rule, which misreads these four. DfT's November 2017 file has the same fault for 48 payments from August (£0.75m). One IOPC credit (−£33,228) counts nine times, because eight files give its date as 00/01/1900 and a line with no date is never matched as a repeat.
- DfE's transfer rows run to July 2021 (16 rows, £2,587.2m from April 2020); the 44 rows from August 2021 (£1,896.0m) are payments. DfE 2020-21's cash March index falls from 1.24 to 0.96, below its accruals index (1.05). DfE 2021-22's rises from 1.02 to 1.03.
- MoJ 2018-19 has eleven complete months, so it leaves the comparable years and the complete years.
- The abbreviation and council changes move K28 in the third decimal place for DfT and Cabinet Office; no department-year crosses the gate.
- New figures, approved by me for the finding on 01/01/2027:
  - Cash vs accruals (ADR 0030): 58 of the 101 department-years with matched cash are comparable (59 before). The accruals March index is higher than the cash March index in 46 of 55, and April cash is above the run rate in 44 of 57. Medians: K07 1.25, K08 1.24, K30 1.49 (without the COVID years 1.19, 1.27 and 1.47). Pooled: K07 1.14, K08 1.32, K30 1.27.
  - What gets bought in March (ADR 0031): 92 complete department-years, 79 of them with a March excess to share out; the March excess on private-sector cash is £10.9bn. Transport services (£1.9bn), construction (£1.8bn) and IT (£1.1bn) are still the largest parts, and research and development (2.67) and supplies and inventory (2.21) the highest indices. March is less concentrated in 72 of 92 department-years (median ΔHHI −88). 6,045 lines of £1m or more fall in March, against 4,637 on average in the other months.
- The dbt unit tests cover a year-to-date file, DfE's two later wordings and a company with a public body's initials. Undoing any one of those three rules fails its test. The two seed changes have no test.
