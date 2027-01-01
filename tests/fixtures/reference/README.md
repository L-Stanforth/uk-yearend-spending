# Public Spending Statistics fixture

`PSS_Nov_2026_Budgets_trimmed.xlsx` is HM Treasury's Public Spending Statistics November 2026 tables workbook ([source workbook](https://assets.publishing.service.gov.uk/media/6af47511a4004bdbe54e54fe/PSS_Nov_2026_Budgets.xlsx)) with every sheet, the shared strings and the workbook parts kept byte for byte. Only the parts the reader never opens are left out (document properties, custom XML, sensitivity label and printer settings), which brings it under 50 KB. It parses to the same 1,740 figures as the full workbook. The PESA 2026 chapter 1 workbook has the same layout and is too large to keep whole, so it has no fixture.

Rebuild it with `uv run python scripts/trim_k24_fixtures.py` (see `../oscar2/README.md`).

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).

# Recipient sector fixtures

`pscgdec2026_trimmed.xlsx` is the Office for National Statistics' public sector classification guide, December 2026 edition ([source workbook](https://www.ons.gov.uk/file?uri=/methodology/classificationsandstandards/economicstatisticsclassifications/introductiontoeconomicstatisticsclassifications/pscgdec2026.xlsx)), cut down to its "Organisation|Institutional Unit" sheet: the notes and header rows as published and six bodies, written as inline strings. Between them they cover a body that closed (the Education Funding Agency), one reclassified (The Royal Bank of Scotland plc), a closed body the guide marks private with no history (Public Health England), a public corporation with NHS in its name, local government and a department. `govuk_organisations_trimmed.json` is three organisations from a GOV.UK Organisations API snapshot, in the loader's format.

Rebuild both with `uv run python scripts/trim_k19_fixtures.py`, after fetching the guide and snapshotting the organisations.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
