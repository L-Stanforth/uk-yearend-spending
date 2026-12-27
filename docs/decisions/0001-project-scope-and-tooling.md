# 0001. Project: UK government spend analytics, hybrid BI, free tools only

Date: 21/12/2026. Status: accepted. **BI amended by [ADR 0014](0014-metricflow-semantic-layer.md)**: the Power BI model is replaced by a MetricFlow semantic layer in the dbt project, because licensed Windows on a Mac isn't free. **Evidence pinned to its legacy open-source release by [ADR 0018](0018-legacy-evidence-for-the-public-site.md)**: the new Evidence has no static export.

## Context
My portfolio has a statistics project (UFC peak age) and a data engineering project (quote-to-cash lakehouse). I want a finance analytics project next, aimed at **finance / FP&A analyst** roles. Five candidates and three BI options are compared in [ideas.md](../ideas.md).

## Decision
1. **Subject:** UK central government spending over £25k (idea B), framed as **spend analytics**, a real corporate finance function (spend cube, supplier concentration, budget phasing).
2. **Headline question:** do departments rush to spend at financial year end (March)? This is the "use it or lose it" effect of annual budgets, which is an FP&A topic in its own right.
3. **BI:** hybrid. dbt + DuckDB builds the gold layer. Evidence.dev serves a free public demo on GitHub Pages. A Power BI semantic model (PBIP/TMDL in git) sits on the same gold layer.
4. **Budget:** free only. Local tools, GitHub Actions and GitHub Pages.

## Consequences
- Because the audience is finance hiring managers, the finance methods and the written finding carry the most weight. Engineering stays lighter than in Q2C.
- Free only means the Power BI model is **not published** to the Power BI service, which needs a licence. It lives in git, gets checked in CI where a free tool allows, and the README shows screenshots. Authoring it needs Power BI Desktop, which is Windows-only. How I get Windows access is still open.
- Real data means a lot of cleaning: formats differ by department, and some months are missing. Matching supplier names across files is a known hard part.
- To check in the design phase: whether HM Treasury's published budget and outturn data (OSCAR / PESA) is detailed enough to add a true **budget vs actual** view. I haven't confirmed its granularity yet.
