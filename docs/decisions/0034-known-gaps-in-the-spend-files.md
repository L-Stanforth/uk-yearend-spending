# 0034. Known gaps in the £25k files: an incomplete month isn't covered

Date: 31/12/2026. Status: accepted, **one more gap added by [ADR 0038](0038-spend-file-review-fixes.md)** (MoJ April 2018, a re-dated copy of March) **and one by [ADR 0041](0041-spend-lines-counted-twice-and-councils.md)** (DWP January 2025, which repeats late December). Amends [ADR 0028](0028-spend-lines-in-silver.md) (when K23 counts a month as covered) and [ADR 0030](0030-cash-vs-accruals.md) (which months the cash comparison counts, and when the Home Office's grants stop).

## Context
K23 counted a month as covered when any file spanned it, and the cash comparison counted a month when it had any matched line. Neither notices a month that is only partly published. A low total doesn't prove a gap either: a department can pay early or late. So I looked for thin months and then asked where the money went, over private and third sector lines:
- **Finding them.** Of the suppliers paid in at least three quarters of the months within six either side, how many were paid that month? The median month has 86% to 96% of them, depending on the department. I looked at the lowest ones that carry a published figure.
- **Testing them.** Is a file absent, or does it stop partway through the month? If not, take the dip with the ordinary month each side of it, and compare their average with the median of the other months within six. Payments made early or late leave that at about 100%. Payments that were never published leave it short.

Every file I compared is the same size as GOV.UK's, and no row was rejected. What I found:
- **DWP** has seven incomplete months. December 2017 and February 2018 stop at the 13th and 14th, and March 2019 starts on the 27th. June and July 2017 and May and June 2019 have 38 to 66 lines of £25,000 or more, against 414 to 1,041 in the months around them, and the money comes to 58% to 73% of usual. The low months before March gave K07s of 1.77 for 2017-18 and 2.05 for 2019-20; the low March gave 0.18 for 2018-19.
- **MoJ, April 2017.** There is no prison and probation service file. April is 2016-17's K08 and part of 2017-18's run rate.
- **Home Office, October 2020.** The money comes to 55% of usual, lower than 99% of its ordinary months.
- **Home Office, March 2017.** Nothing is missing, but the amounts are wrong. All 171 transactions of three or more lines repeat one amount on every line, against 1 of 94 in February. West Yorkshire's police grant is four lines of £185,482, where February has five amounts up to £14.3m. The ODS copy on GOV.UK has the same amounts as the CSV, and no other file from the ten named departments does this. The first sign was a K07 of 0.42 for 2016-17.
- **Home Office, from December 2018.** Police and council grants stop, from £1,373.8m in November to £0.2m. ADR 0030 put this at April 2019. Eight months with grants and four without gave a K07 of 0.19 for 2018-19. Payments to the private and third sector carry on as before (89% of regular suppliers paid).

These looked like gaps and stay in, because the money turns up in the months around them:

| Month | Money around the dip, % of usual | What happened |
|---|---|---|
| MoD November 2016 | 105% | "Emergency manual payments" only, then £669m "on account" on 21 to 28 December |
| Home Office July 2018 | 109% | June is high |
| Cabinet Office November 2023 | 104% | The Government Property Agency's October and December are high |
| DHSC January 2022 | 144% | That month's total is normal. The suppliers only looked different, because the file cut their names ([ADR 0035](0035-restoring-cut-supplier-names.md)) |
| DWP April 2020 | 108% | March is high |
| DWP January 2020 | 86% | December is high. 15% of DWP's ordinary months are lower |
| MoJ January 2017 | 84% | December is high, and the entity names for the courts, legal aid and headquarters change in January, which may mean a new finance system. 7% of MoJ's ordinary months are lower |
| DfE September 2017 | 84% | The Education and Skills Funding Agency pays less from August to October. 4% of DfE's ordinary months are lower |

The last three aren't proven either way. DWP's changes nothing, as 2019-20 has two other gaps. Without its low month, MoJ's K07 for 2016-17 would be 1.00, not 1.05.

## Options
1. **Flag thin months by a rule on lines or value.** It would have taken out MoD's November 2016, when the payments were late, not unpublished.
2. **List known gaps in a reviewed seed** (chosen), as `explained_rejects` does for K27: a register of data quality exceptions, each with its evidence.
3. **Leave them in and caveat them.** The site would still show indices I know are wrong.

## Decision
The `spend25k_known_gaps` seed has one row per department and month, with what is missing and why.
- **`payments`**: payments of every kind are missing, or published with the wrong amounts. K23 doesn't count the month, so K20, K21 and the March excess are null for that year.
- **`grants only`**: only grants to public bodies are missing. K23 still counts the month, because K20 to K22 use private and third sector lines, which are complete.
- **Both** leave `int_cash_month`, so the cash comparison treats the month as missing: the year is *incomplete months*, and the April before it has no K08.

The Home Office's grant rows stop at March 2019. From 2019-20 no month has the grants, and K28 (0.14 to 0.24) already fails the gate.

## Consequences
- With the stage 3 review's other fixes, comparable department-years go from 64 to 58 ([ADR 0030](0030-cash-vs-accruals.md)) and complete years for K20 to K22 from 99 to 93 ([ADR 0031](0031-what-gets-bought-in-march.md)).
- Lines from these months stay in silver and in the K19 transfers, which add up what was published. For 2016-17 that includes the Home Office's wrong March amounts, so its police grants are too low there.
- The seed only knows the gaps I've looked at. A new one needs a row, and a row comes out if the department publishes the missing file or corrects the wrong one.
