# 0029. £25k recipient sector (K19): the references, the cascade and the review seed

Date: 28/12/2026. Status: accepted. Amends doc 03's K19 (the references and their order) and builds on [ADR 0028](0028-spend-lines-in-silver.md) (the £25k lines in silver). Keeps to [ADR 0007](0007-tagged-data-releases.md): no supplier or £25k line-level data is published. Decided in stage 3, chunk 4. The Consequences use the 01/01/2027 build, which leaves out DfE's internal transfers ([ADR 0028](0028-spend-lines-in-silver.md)); the Context keeps what I measured on 28/12/2026.

## Context
Q4 asks what gets bought in March, so the cash metrics need to know which £25k lines are purchases from the private and third sector and which are money moving between public bodies. Doc 03 set out a six-step cascade for K19: the ONS public sector classification guide, Get Information About Schools (GIAS), the GOV.UK organisations list, the published supplier type, a reviewed seed, then a company-style name. I measured it against the 5.16m lines in FY 2016-17 to 2025-26 (£3.89tn counted either way) on 28/12/2026:
- **GIAS can't be used.** Its download site's robots.txt disallows every path, and the project only uses sources that allow automated access. GIAS was also only there for schools and academy trusts, and the ONS guide covers those en bloc: it lists academies, academy trusts, free schools, FE and sixth form colleges, NHS trusts, integrated care boards, councils, combined authorities, police and crime commissioners and fire and rescue authorities as classes rather than by name.
- **Supplier names vary.** 74,131 spellings come down to 55,375 normalised names. The same body appears with and without "Ltd", with a supplier number in front (`00000071 - HM Revenue & Customs`), a cost code behind (`NHS England CBA033`), "H M" for HM, "CC" for County Council or a trading-as tail.
- **Only DHSC publishes a supplier type**, on 210,701 of its 212,590 lines.
- **Value is concentrated.** Each department's top 50 suppliers over the period are 430 names, and they hold 72% of the value.
- **The ONS guide has dates, and some traps.** RBS left the public sector on 1 June 2024 and SSCL on 29 September 2017; AWE plc joined central government on 1 July 2021. But the guide marks a closed body "Not in the Public Sector" (Public Health England from October 2021, with no previous classification), and gives "Not in the Public Sector" as the previous class of a body that didn't exist under that name yet (MHCLG, renamed from DLUHC in July 2024, was also MHCLG from 2018 to 2021).
- **DfE publishes placeholders.** About 50 DfE lines with the supplier "Various" are worth £210bn, around £3bn each, coded "Various" and "Redactions". They are batch totals, not single payments. The review found that 48 of them (£205bn) are DfE's monthly payment to its own funding agency, so they're now left out as internal transfers.

## Options
1. **Doc 03's cascade as written**, with GIAS. Not possible under the source rules.
2. **The ONS guide and GOV.UK, plus the ONS en-bloc classes as name rules** in GIAS's place, with a hand-reviewed seed for the top suppliers.
3. **Fuzzy matching** (edit distance or embeddings) against the reference names. It would match more, but every match would be a judgement I couldn't check or explain line by line.

## Decision
Option 2.
- **References.** The ONS guide (December 2026 edition, 3,382 bodies, pinned by sha256 in `sources/reference_pscg.csv`) and a snapshot of the GOV.UK organisations list (1,274, including 604 closed bodies, through the Organisations API) go into bronze as published. Both are Open Government Licence v3.0 and allow automated access.
- **Normalising.** `normalise_supplier_name` upper-cases the name and removes brackets, punctuation, a leading supplier number of five digits or more, a leading THE, a trading-as tail, a trailing cost code and trailing legal forms (LTD, PLC, LLP and others). It also reads "H M" as HM and CC as COUNTY COUNCIL. A unit test pins each rule.
- **Cascade** (`int_recipient_sector`), first match wins:
  1. **Reviewed**: the `supplier_sector_review` seed.
  2. **Placeholder**: a blank, "Various", "Redacted" or similar is unclassified.
  3. **Reference**: an exact normalised match to the ONS guide or GOV.UK. The ONS guide wins where both list a body; GOV.UK abbreviations count only at three letters or more.
  4. **Name rule**: the ONS en-bloc classes by name (NHS bodies; councils, combined authorities, PCCs, schools, academies and colleges). A university is never a college.
  5. **Prefix**: the longest public-sector reference name the supplier starts with, if it's two words and ten characters or more (`NETWORK RAIL INFRASTRUCTURE`). Name rules come first, because a prefix once matched an NHS trust to a private company sharing its town's name.
  6. **Supplier type**: DHSC's published type.
  7. **Company form**: a legal or organisation word in the name as published, which makes it private and third sector.
  8. Anything else is **unclassified**.
- **Dates (SCD Type 2).** Each supplier has a sector per date range, and each line takes the one in force on its payment date (the file's first month when undated). A closed body keeps the sector it had. A reclassified body has its previous sector until the new one applies. "Not in the Public Sector" before a live body's date means it didn't exist yet. Where the guide has a body as private with no history and GOV.UK lists it, GOV.UK wins.
- **Sectors.** ONS central government is central government, except NHS bodies, which are NHS (NHS Blood and Transplant too, though the ONS has it as a public corporation). ONS local government, academies, schools and colleges are local government and schools, the sector doc 03 defines, even though the ONS puts academies and FE colleges in central government. Public corporations, foreign governments and international bodies (OCCAR, the European Commission) are other public sector. Every class outside the public sector is private and third sector.
- **The review seed** holds the 430 top-50 suppliers, with 445 rows (some have dated rows) and the evidence for each sector. I checked every one. The cascade's answer was right for most; I corrected about 50, mainly train operators, international bodies and bodies whose ONS name differs from the name in the files. The seed was approved as drafted on 28/12/2026.
- **K25** (classification coverage) is in `mart_data_quality` by department and FY. **K26** (top-supplier review) is in `mart_supplier_review`, as the review covers the whole period. `mart_transfers` holds the cash by sector and month.
- **Deferred to chunk 6.** Postcode-assisted supplier grouping, and `is_individual_suspected` for payments to individuals. A rule on name shape (two or three words, no organisation word) flagged 10,529 suppliers worth £78bn, far too broad to use.

## Consequences
- By value: NHS 40.6%, local government and schools 29.4%, central government 15.1%, private and third sector 11.6% (£424bn), unclassified 2.4% and other public sector 0.9%. The private and third sector slice is what the Q4 metrics measure; the public flows stay in `mart_transfers`, never dropped.
- K25 is 0.976 overall, and every department meets the 90% target: Cabinet Office 0.961, DfE 0.955, DfT 0.957, DHSC 0.999, DWP 0.946, HMRC 0.982, HM Treasury 0.992, Home Office 0.981, MoD 0.980 and MoJ 0.910. DfE was 0.827 while its internal transfers counted; its lowest year is now 2020-21 (0.928). K26 is 100% for every department except DfE (98%): leaving out the transfers brought one unreviewed name into its top 50, East Sussex council, which the name rule already puts in local government and schools. A future release will lower K26 the same way when a new supplier enters a top 50.
- The seed puts 430 organisation names from the £25k files in the repository. All are organisations, none are people. They're never in a data release (the allowlist says so).
- DfT June 2020's 214 HS2 rows (£243m), with the supplier in the transaction number column (ADR 0028), have no supplier and stay unclassified.
- The chunk's models take about 4 s of the real `dbt build`, and peak memory is unchanged at 7.8 GB. The build now takes 96 s, because the scheduler runs `stg_spend_line` (15 s on its own) alongside the OSCAR models.
- 17,565 suppliers worth £78bn (2.1% of value) are still unmatched: no reference match and no legal form in the name. Most are small (the median is £118k over the period), but 138 are over £100m each, and they're the next ones to review if K25 needs to rise. Payments to individuals are among the small ones, for chunk 6's flag.
