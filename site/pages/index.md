---
title: Do UK departments rush to spend before 31 March?
---

This site looks at whether UK central government departments spend more in March, the last month of the financial year, and whether their own forecasts see it coming. It uses HM Treasury's OSCAR data for 2016-17 to 2025-26.

Two pages are built so far:

- [Phasing: is March above the run rate?](/phasing) compares each department's March spending with its April to February average.
- [Data and method](/data-and-method) shows how the numbers were checked, the spike test result and the method notes.

The overview, budget vs actual, forecast accuracy and "what gets bought in March" pages aren't built yet. They come in later stages of the project.

Data release: <Value data={release} column=tag />

```sql release
SELECT tag FROM yearend.release
```
