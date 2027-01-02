---
title: Data and method
hide_toc: true
---

```sql release
SELECT tag FROM yearend.release
```

```sql publication_options
-- A short label, so the dropdown fits a 320px screen (WCAG 1.4.10)
SELECT DISTINCT
    publication,
    replace(publication, 'Public Spending Statistics', 'PSS') AS publication_label,
    is_headline
FROM yearend.reconciliation
```

```sql answer
SELECT
    'Against ' || publication || ', ' || count(*) FILTER (WHERE is_within_tolerance) || ' of ' || count(*)
    || ' department totals are within tolerance. ' || count(*) FILTER (WHERE NOT is_within_tolerance AND known_difference IS NULL)
    || ' breaches are unexplained and ' || count(*) FILTER (WHERE NOT is_within_tolerance AND known_difference IS NOT NULL)
    || ' are explained.' AS sentence
FROM yearend.reconciliation
WHERE is_headline
GROUP BY publication
```

<Value data={answer} column=sentence emptySet=pass emptyMessage="No reconciliation results in this release." />

This page shows how far the numbers can be trusted, the spike test result and the method behind them. Every number on the site comes from one data release:

Data release: <Value data={release} column=tag />

## Coverage of the £25k spend files

```sql coverage_cells
SELECT
    quality.group_code,
    quality.fy,
    departments.department,
    CASE
        WHEN quality.k23_coverage = 1
            THEN '<span aria-hidden="true" style="color: var(--status-good)">✓</span> 12 of 12'
        WHEN quality.months_covered = 0
            THEN '<span aria-hidden="true" style="color: var(--status-critical)">✕</span> No files'
        ELSE '<span aria-hidden="true" style="color: var(--status-warning)">◐</span> ' || quality.months_covered::INTEGER || ' of '
            || quality.months_expected::INTEGER || ', missing ' || coalesce(quality.months_missing, 'some months')
    END || coalesce('<br>K25 ' || format('{:.0f}', 100 * quality.k25_classified_share) || '%', '') AS cell
FROM yearend.data_quality AS quality
-- One row per department under its latest name, so a renamed department isn't split
JOIN (
    SELECT group_code, arg_max(department, fy) AS department
    FROM yearend.departments
    GROUP BY group_code
) AS departments
    ON quality.group_code = departments.group_code
```

```sql coverage_grid
SELECT
    department,
    max(cell) FILTER (WHERE fy = '2016-17') AS "2016-17",
    max(cell) FILTER (WHERE fy = '2017-18') AS "2017-18",
    max(cell) FILTER (WHERE fy = '2018-19') AS "2018-19",
    max(cell) FILTER (WHERE fy = '2019-20') AS "2019-20",
    max(cell) FILTER (WHERE fy = '2020-21') AS "2020-21",
    max(cell) FILTER (WHERE fy = '2021-22') AS "2021-22",
    max(cell) FILTER (WHERE fy = '2022-23') AS "2022-23",
    max(cell) FILTER (WHERE fy = '2023-24') AS "2023-24",
    max(cell) FILTER (WHERE fy = '2024-25') AS "2024-25",
    max(cell) FILTER (WHERE fy = '2025-26') AS "2025-26"
FROM ${coverage_cells}
GROUP BY department
ORDER BY department
```

```sql coverage_answer
SELECT
    count(*) FILTER (WHERE k23_coverage = 1) || ' of ' || count(*) || ' department-years have complete £25k files for all twelve months. Classification coverage (K25) is '
    || format('{:.1f}', 100 * sum(spend_value_m * k25_classified_share) / sum(spend_value_m)) || '% of their value.' AS sentence
FROM yearend.data_quality
HAVING count(*) > 0
```

<Value data={coverage_answer} column=sentence emptySet=pass emptyMessage="No £25k files in this release." />

<DataTable data={coverage_grid} rows=12 emptySet=pass emptyMessage="No £25k files in this release.">
    <Column id=department title="Department" />
    <Column id="2016-17" title="2016-17" contentType=html />
    <Column id="2017-18" title="2017-18" contentType=html />
    <Column id="2018-19" title="2018-19" contentType=html />
    <Column id="2019-20" title="2019-20" contentType=html />
    <Column id="2020-21" title="2020-21" contentType=html />
    <Column id="2021-22" title="2021-22" contentType=html />
    <Column id="2022-23" title="2022-23" contentType=html />
    <Column id="2023-24" title="2023-24" contentType=html />
    <Column id="2024-25" title="2024-25" contentType=html />
    <Column id="2025-26" title="2025-26" contentType=html />
</DataTable>

Each cell shows how many months of the financial year the department's published £25k files cover (K23), with the icon and the words saying the same thing. A missing month is one where no file was published, none could be read, or the files are known to be incomplete or wrong (see Known gaps below). K25 is the share of the year's £25k value with a named supplier and a recipient sector. The cash comparison on [Phasing](/phasing) and everything on [What gets bought](/what-gets-bought) need a full year.

## Reconciliation to published outturn

<Dropdown data={publication_options} name=publication value=publication label=publication_label title="Published figures" order="is_headline desc, publication" />

```sql reconciliation
SELECT
    department,
    fy,
    control_budget,
    oscar_m,
    published_m,
    difference_m,
    difference_pct / 100 AS difference_share,
    CASE
        WHEN is_within_tolerance THEN 3
        WHEN known_difference IS NOT NULL THEN 2
        ELSE 1
    END AS status_order,
    CASE
        WHEN is_within_tolerance THEN '<span aria-hidden="true" style="color: var(--status-good)">✓</span> Within tolerance'
        WHEN known_difference IS NOT NULL THEN '<span aria-hidden="true" style="color: var(--status-warning)">ℹ</span> Explained, see below'
        ELSE '<span aria-hidden="true" style="color: var(--status-critical)">⚠</span> Breach'
    END AS status,
    known_difference
FROM yearend.reconciliation
WHERE publication = '${inputs.publication.value}'
ORDER BY status_order, department, fy, control_budget
```

Our latest-release OSCAR outturn (K24) against HM Treasury's published outturn, by department, year and budget. Public Spending Statistics (PSS) November 2026 is the headline comparison; PESA 2026 (July) is the earlier one. The tolerance is ±1% or £50m, whichever is larger.

K24 is built the way HM Treasury publishes outturn, so it differs from controllable spend in two ways on purpose. It counts only Confirmed and Locked rows, and it leaves out DEL income rows coded neither resource nor capital. Controllable spend keeps both (ADR 0015). Ministry of Defence and Scotland's unexplained breaches are still being looked into.

<DataTable data={reconciliation} rows=15 search=true emptySet=pass emptyMessage="No reconciliation rows for this publication.">
    <Column id=department title="Department" />
    <Column id=fy title="FY" />
    <Column id=control_budget title="Budget" />
    <Column id=oscar_m title="Ours £m" fmt="#,##0.0" />
    <Column id=published_m title="Published £m" fmt="#,##0.0" />
    <Column id=difference_share title="Difference" fmt="0.00%" />
    <Column id=status title="Status" contentType=html />
</DataTable>

The explained differences:

```sql explained
SELECT department, fy, control_budget, known_difference
FROM ${reconciliation}
WHERE known_difference IS NOT NULL
```

<DataTable data={explained} emptySet=pass emptyMessage="No explained differences for this publication.">
    <Column id=department title="Department" />
    <Column id=fy title="FY" />
    <Column id=control_budget title="Budget" />
    <Column id=known_difference title="Explanation" wrap=true />
</DataTable>

## Data quality

### Top-supplier review (K26)

```sql supplier_review
SELECT
    departments.department,
    review.suppliers_top,
    review.suppliers_reviewed,
    review.k26_reviewed_share,
    review.value_top_m
FROM yearend.supplier_review AS review
JOIN (
    SELECT group_code, arg_max(department, fy) AS department
    FROM yearend.departments
    GROUP BY group_code
) AS departments
    ON review.group_code = departments.group_code
ORDER BY departments.department
```

Each department's 50 largest £25k suppliers over the period had their recipient sector checked by hand (ADR 0029). The list itself names suppliers, so it isn't published; this table shows how much of it was reviewed.

<DataTable data={supplier_review} rows=12 emptySet=pass emptyMessage="No supplier review in this release.">
    <Column id=department title="Department" />
    <Column id=suppliers_top title="Top suppliers" fmt="#,##0" />
    <Column id=suppliers_reviewed title="Reviewed" fmt="#,##0" />
    <Column id=k26_reviewed_share title="K26 reviewed" fmt="0%" />
    <Column id=value_top_m title="Their value £m" fmt="#,##0" />
</DataTable>

### Rows rejected when reading the files (K27)

```sql rejects
SELECT
    source_era,
    count(*) AS files,
    sum(rows_read) AS rows_read,
    sum(rows_rejected) AS rows_rejected,
    sum(rows_explained) AS rows_explained,
    sum(rows_unexplained) AS rows_unexplained
FROM yearend.parse_rejects
GROUP BY source_era
ORDER BY source_era
```

```sql rejects_answer
SELECT
    'Rejected: ' || format('{:,}', sum(rows_rejected)::BIGINT) || ' of ' || format('{:,}', sum(rows_read)::BIGINT)
    || ' rows read, across ' || count(*) || ' files. Unexplained: ' || format('{:,}', sum(rows_unexplained)::BIGINT) || '.' AS sentence
FROM yearend.parse_rejects
HAVING count(*) > 0
```

<Value data={rejects_answer} column=sentence emptySet=pass emptyMessage="No parse results in this release." />

<DataTable data={rejects} emptySet=pass emptyMessage="No parse results in this release.">
    <Column id=source_era title="Source" />
    <Column id=files title="Files" fmt="#,##0" />
    <Column id=rows_read title="Rows read" fmt="#,##0" />
    <Column id=rows_rejected title="Rejected" fmt="#,##0" />
    <Column id=rows_explained title="Explained" fmt="#,##0" />
    <Column id=rows_unexplained title="Unexplained" fmt="#,##0" />
</DataTable>

### Missing returns and arrears

A department that is missing, all zero or entirely Locked in an in-year return (R0 to R12) gets null metrics for that return, never zero. These are the named departments' null in-year returns.

```sql null_returns
SELECT
    departments.department,
    flags.fy,
    string_agg('R' || flags.return_no::BIGINT, ', ' ORDER BY flags.return_no) AS returns,
    count(*) FILTER (WHERE flags.is_missing) AS missing,
    count(*) FILTER (WHERE flags.is_all_locked) AS all_locked,
    count(*) FILTER (WHERE flags.is_all_zero) AS all_zero
FROM yearend.return_flags AS flags
JOIN yearend.departments AS departments
    ON flags.group_code = departments.group_code
    AND flags.fy = departments.fy
WHERE flags.is_null_return
    AND flags.return_no <= 12
    AND departments.is_named_10
GROUP BY ALL
ORDER BY departments.department, flags.fy
```

<DataTable data={null_returns} rows=10 emptySet=pass emptyMessage="No null in-year returns for the named departments.">
    <Column id=department title="Department" />
    <Column id=fy title="FY" />
    <Column id=returns title="Null returns" />
    <Column id=missing title="Missing" />
    <Column id=all_locked title="All Locked" />
    <Column id=all_zero title="All zero" />
</DataTable>

A department-year is in arrears when its R12 March equals its R11 March: March wasn't reported in R12, so its first-reported metrics (K03b, K31b to K33b) are n/a. Arrears department-years among the included groups:

```sql arrears
SELECT DISTINCT
    departments.department,
    flags.fy,
    CASE WHEN departments.is_named_10 THEN 'Yes' ELSE 'No' END AS named_department
FROM yearend.return_flags AS flags
JOIN yearend.departments AS departments
    ON flags.group_code = departments.group_code
    AND flags.fy = departments.fy
WHERE flags.is_arrears
ORDER BY departments.department, flags.fy
```

<DataTable data={arrears} rows=10 search=true emptySet=pass emptyMessage="No arrears department-years in this release.">
    <Column id=department title="Department" />
    <Column id=fy title="FY" />
    <Column id=named_department title="Named department" />
</DataTable>

### Department-years left out of the spike test

COVID years (2020-21 and 2021-22) are left out by design. These are the other headline gate years that were left out, and why. MoD 2025-26 is the notable one: its first-reported non-pay March is a large negative figure against a positive run rate, which looks like an anomaly in the R12 return rather than spending (ADR 0013).

```sql spike_exclusions
SELECT
    names.department,
    exclusions.fy,
    exclusions.gate_exclusion_reason,
    exclusions.non_pay_mar_m,
    exclusions.non_pay_run_rate_m
FROM yearend.spike_exclusions AS exclusions
JOIN yearend.departments AS names
    ON exclusions.group_code = names.group_code
    AND exclusions.fy = names.fy
WHERE exclusions.variant = 'headline'
    AND exclusions.gate_exclusion_reason <> 'COVID regime'
ORDER BY names.department, exclusions.fy
```

<DataTable data={spike_exclusions} emptySet=pass emptyMessage="No other gate years were left out.">
    <Column id=department title="Department" />
    <Column id=fy title="FY" />
    <Column id=gate_exclusion_reason title="Reason" />
    <Column id=non_pay_mar_m title="Non-pay March, first reported £m" fmt="#,##0.0" />
    <Column id=non_pay_run_rate_m title="Non-pay run rate £m" fmt="#,##0.0" />
</DataTable>

### Pay vs annual accounts (K35)

The spike test leans on the pay slice, so I check it against the staff costs in each department's audited annual report and accounts, for 2018-19 and 2023-24. The tolerance is ±10%. Where a difference is expected and measured, it's listed rather than tested (ADR 0016). 2023-24 compares on current boundaries, because its only OSCAR outturn is the November 2026 annual file.

```sql pay_accounts
SELECT
    department,
    fy,
    oscar_source,
    oscar_rdel_pay_m,
    accounts_staff_costs_m,
    k35_ratio,
    CASE
        WHEN expected_difference IS NOT NULL THEN '<span aria-hidden="true" style="color: var(--status-warning)">ℹ</span> Listed, not tested'
        WHEN is_within_tolerance THEN '<span aria-hidden="true" style="color: var(--status-good)">✓</span> Within ±10%'
        ELSE '<span aria-hidden="true" style="color: var(--status-warning)">⚠</span> Outside ±10%'
    END AS status,
    expected_difference,
    url,
    'Accounts, page ' || printed_page::BIGINT AS source_label,
    source_title
FROM yearend.pay_accounts
ORDER BY department, fy
```

<DataTable data={pay_accounts} rows=20 wrapTitles=true emptySet=pass emptyMessage="No pay checks in this release.">
    <Column id=department title="Department" />
    <Column id=fy title="FY" />
    <Column id=oscar_source title="OSCAR source" />
    <Column id=oscar_rdel_pay_m title="OSCAR RDEL pay £m" fmt="#,##0.0" />
    <Column id=accounts_staff_costs_m title="Accounts staff costs £m" fmt="#,##0.0" />
    <Column id=k35_ratio title="Ratio" fmt="0.000" />
    <Column id=status title="Status" contentType=html />
    <Column id=url title="Source" contentType=link linkLabel=source_label openInNewTab=true />
</DataTable>

The expected differences, and the reports the figures come from:

```sql pay_expected
SELECT department, fy, expected_difference, source_title
FROM ${pay_accounts}
WHERE expected_difference IS NOT NULL
```

<DataTable data={pay_expected} emptySet=pass emptyMessage="No expected differences in this release.">
    <Column id=department title="Department" />
    <Column id=fy title="FY" />
    <Column id=expected_difference title="Expected difference" wrap=true />
    <Column id=source_title title="Report" wrap=true />
</DataTable>

## Spike test: is the March spike specific to non-pay?

```sql spike_variants
SELECT
    variant_order,
    variant_label,
    excess_mar AS pooled_excess,
    valid_department_count,
    passing_department_count,
    CASE
        WHEN is_insufficient_data THEN '? Insufficient data'
        WHEN spike_test_outcome = 'Bookkeeping' THEN '≈ Bookkeeping'
        WHEN spike_test_outcome = 'Non-pay-specific March excess' THEN '↑ Non-pay-specific March excess'
        WHEN spike_test_outcome = 'Mixed' THEN '± Mixed'
        ELSE spike_test_outcome
    END AS outcome
FROM yearend.spike_test
WHERE group_code = 'all'
ORDER BY variant_order
```

```sql spike_answer
WITH headline AS (
    SELECT spike_test_outcome, valid_department_count, passing_department_count
    FROM yearend.spike_test
    WHERE group_code = 'all' AND variant = 'headline'
),

changes AS (
    SELECT string_agg(variant_label || ': ' || spike_test_outcome, '. ' ORDER BY variant_order) AS changed
    FROM yearend.spike_test
    WHERE group_code = 'all'
        AND spike_test_outcome <> (SELECT spike_test_outcome FROM headline)
)

SELECT
    'The headline outcome is ' || headline.spike_test_outcome || '.'
    || CASE
        WHEN changes.changed IS NULL THEN ' Every other variant agrees.'
        ELSE ' It isn''t robust. ' || changes.changed || '.'
    END
    || ' Department by department, ' || headline.passing_department_count::BIGINT || ' of '
    || headline.valid_department_count::BIGINT || ' valid named departments pass.' AS sentence
FROM headline
CROSS JOIN changes
```

<Value data={spike_answer} column=sentence emptySet=pass emptyMessage="No spike test result in this release." />

The test asks whether the March spike is year-end accounting that hits pay and non-pay alike, or a March excess specific to non-pay. For each named department it pools the gate years and compares the non-pay March index with the pay March index, all from first-reported data (R12). The pooled result is a ratio of sums, so it weights departments by size: at the gate, DHSC and DfE were 78% of the pooled non-pay base (ADR 0013). That's why the result without them is shown beside the headline.

The thresholds were fixed before any result was computed (ADR 0006, ADR 0012), checked in this order:

1. ≈ **Bookkeeping** if the pooled excess across valid departments is below 0.05.
2. ↑ **Non-pay-specific March excess** if at least 8 departments are valid and at least 6 pass.
3. ± **Mixed** otherwise. Fewer than 8 valid departments is reported as insufficient data.

A department is valid with at least 3 usable gate years. It passes when its March excess is above zero and beats at least 10 of its 11 placebo months (K34).

<DataTable data={spike_variants} wrapTitles=true emptySet=pass emptyMessage="No spike test result in this release.">
    <Column id=variant_label title="Variant" />
    <Column id=pooled_excess title="Pooled excess" fmt="0.000" />
    <Column id=valid_department_count title="Valid departments" />
    <Column id=passing_department_count title="Passing" />
    <Column id=outcome title="Outcome (K36)" />
</DataTable>

### March against the placebo months, headline variant

```sql spike_departments
SELECT
    spike.group_code,
    names.department,
    spike.gate_year_count,
    spike.excess_mar,
    spike.placebo_rank,
    CASE
        WHEN NOT spike.is_valid THEN 'Not valid'
        WHEN spike.is_pass THEN '✓ Pass'
        ELSE '✕ Fail'
    END AS result,
    CASE
        WHEN NOT spike.is_valid THEN 'Not valid'
        WHEN spike.is_pass THEN '✓ Pass'
        ELSE '✕ Fail'
    END
    || coalesce(': beats ' || spike.placebo_rank::BIGINT || ' of 11', '') AS chart_subtitle
FROM yearend.spike_test AS spike
JOIN (
    SELECT group_code, arg_max(department, fy) AS department
    FROM yearend.departments
    GROUP BY group_code
) AS names
    ON spike.group_code = names.group_code
WHERE spike.variant = 'headline'
ORDER BY names.department
```

```sql spike_strip
SELECT
    spike.group_code,
    months.month_no,
    months.month,
    [
        spike.excess_apr, spike.excess_may, spike.excess_jun, spike.excess_jul, spike.excess_aug, spike.excess_sep,
        spike.excess_oct, spike.excess_nov, spike.excess_dec, spike.excess_jan, spike.excess_feb, spike.excess_mar
    ][months.month_no] AS excess,
    CASE WHEN months.month_no = 12 THEN 'March' ELSE 'Placebo month' END AS kind
FROM yearend.spike_test AS spike
CROSS JOIN (
    VALUES
        (1, 'Apr'), (2, 'May'), (3, 'Jun'), (4, 'Jul'), (5, 'Aug'), (6, 'Sep'),
        (7, 'Oct'), (8, 'Nov'), (9, 'Dec'), (10, 'Jan'), (11, 'Feb'), (12, 'Mar')
) AS months (month_no, month)
WHERE spike.variant = 'headline'
    AND spike.group_code <> 'all'
ORDER BY spike.group_code, months.month_no
```

Each chart is one department: accruals, non-pay excess over pay in index points, first reported, source OSCAR. The blue dot is March (month 12) and the grey dots are the 11 placebo months (1 = April). Each placebo month is tested the way March is: its non-pay excess over pay, against the average of the other placebo months. Each department has its own scale, because the test compares March with that department's own months.

<Grid cols=2>
{#each spike_departments as department}
<ScatterPlot
    data={spike_strip.where(`group_code = '${department.group_code}'`)}
    x=month_no
    y=excess
    series=kind
    xType=category
    sort=false
    legend=false
    seriesColors={{"Placebo month": "context", "March": "selected"}}
    yFmt="0.00"
    xAxisTitle="false"
    yAxisTitle="false"
    title={department.department}
    subtitle={department.chart_subtitle}
    chartAreaHeight=140
    emptySet=pass
>
    <ReferenceLine y=0 hideValue=true color=base-content-muted />
</ScatterPlot>
{/each}
</Grid>

<DataTable data={spike_departments} emptySet=pass emptyMessage="No spike test result in this release.">
    <Column id=department title="Department" />
    <Column id=gate_year_count title="Gate years" />
    <Column id=excess_mar title="March excess" fmt="0.000" />
    <Column id=placebo_rank title="Placebo months beaten (K34)" />
    <Column id=result title="Result" />
</DataTable>

## Method notes

**Cash vs accruals.** OSCAR records spending when it's incurred (accruals), and departments' £25k files record it when it's paid (cash). The cash side leaves out payments to central government and NHS bodies, because OSCAR records those as the recipient's own spending. The comparison is drawn only where a year's cash comes to between half and twice the comparable accruals of the same organisations, with twelve months on both sides; that band was fixed before any result was looked at (ADR 0030). Most departments don't say what date their files use. The Home Office says some lines carry an invoice or accounting date.

**Scopes.** The March index, budgets and forecasts use the whole departmental group: every OSCAR organisation, arm's-length bodies included. That's the level control totals apply to. The cash comparison uses only the organisations whose payments appear in a department's £25k files. What gets bought in March uses all of a department's £25k payments to private and third sector suppliers. Some of the files include payments under £25,000, and those count too (ADR 0028).

**What gets bought.** Expense types are each department's own. The ones that make up 95% of each department's private-sector value were put into 18 categories by hand, and keyword rules sort the rest. Supplier concentration compares March with the average of the eleven monthly HHIs; suppliers are normalised names, and no supplier is named anywhere on the site (ADR 0031). Universities count as private and third sector, as the Office for National Statistics classifies them, and further education colleges as local government and schools (ADR 0036).

**Controllable spend.** DEL resource and capital spending, less depreciation, impairments, provisions, disposals, write-offs, notional items and payments out of provisions, none of which involve buying anything at year end (ADR 0008, ADR 0009). DEL income rows coded neither resource nor capital stay in, as control totals count them.

**Year-end revisions.** OSCAR has no Period 13. Monthly figures come from the year's final return. "March as first reported" comes from return R12, the first return with March as an actual, before year-end revisions. K06 is the share of the final March figure that arrived as revisions (ADR 0005).

**Pay control.** Pay is RDEL staff costs. Pay can't be rushed, so a March rise that shows up in pay as much as in non-pay points to year-end accounting. The pay and non-pay indices are n/a when the slice's run rate is zero or less, or below the larger of £2m a month and 5% of the department's RDEL run rate (ADR 0006, ADR 0012). How a non-pay excess may be described depends on a wording rule: it compares the non-pay March excess of department-years that expected, at December, to underspend by more than they could carry forward with the rest. It was run once, on 27/12/2026, on March as first reported from 2016-17 to 2019-20. The excess was smaller, not larger, where departments expected to go over their limit, so it is not linked to the carry-forward position and the site reports the excess and not its cause (ADR 0025). The result is on [Forecast accuracy](/forecast-accuracy).

**Period 0.** OSCAR I keeps some year-end adjustments in Period 0 rather than March. Monthly series use months 1 to 12 only, so March isn't inflated by them. Period 0's share of the year is K37, for OSCAR I years (to 2021-22).

**Included groups.** The accruals pages cover every departmental group with a Budget Exchange band, 38 to 40 a year. Devolved administrations (different carry-forward rules) and parliamentary bodies (budgets set by Parliament) are left out. The filters default to the 10 named departments.

**COVID regime.** 2020-21 and 2021-22 are flagged on every chart across years. The spike test leaves them out.

**Data release.** The site reads one tagged data release rather than the live warehouse. A release is the pipeline's published tables as Parquet files, with no supplier or line-level data, and a tag always means the same files (ADR 0007, ADR 0017). This version of the site reads <Value data={release} column=tag />

**Known gaps.** HM Treasury hasn't published 2023-24 in-year data, so 2023-24 has no monthly figures; its annual outturn is used only for the reconciliation and the pay check. OSCAR Plans stop at 2021-22. The £25k files miss the Ministry of Defence's March 2018. Some months are only partly published, so they count as missing: the Department for Work and Pensions' June, July and December 2017, February 2018, and March, May and June 2019, the Ministry of Justice's April 2017 (no prison service file) and the Home Office's October 2020. The Home Office's March 2017 counts as missing too, because its file repeats one amount on every line of a payment. So do the Ministry of Justice's April 2018 (the courts service's file repeats March with new dates) and the Department for Work and Pensions' January 2025 (its file repeats most of late December). Five Department of Health and Social Care files (January 2022, and February to May 2023) cut supplier names at 20 characters, so the full names are restored from its other files (ADR 0035). The cash comparison never covers the Ministry of Defence (its files are about a third of comparable accruals) and covers the Home Office only in 2017-18 (its files stop including police grants in December 2018). The Department of Health and Social Care's files show about £17bn a month paid to NHS bodies until January 2026 and under £2bn a month from February 2026, so payments to public bodies fall in 2025-26 for that reason. The Ministry of Defence and Scotland reconciliation breaches are unexplained so far.

**Definitions and decisions.** Every metric is defined by its ID in docs/design/03-kpi-definitions.md. The decisions behind the method are the ADRs in docs/decisions/.

**Sources.** HM Treasury's OSCAR data (OSCAR I extracts, OSCAR II in-year and annual files), Public Spending Statistics November 2026, PESA 2026, departments' annual reports and accounts, departments' spending over £25,000 files on GOV.UK, the ONS public sector classification guide, and the GOV.UK organisations list.

Contains public sector information licensed under the [Open Government Licence v3.0](https://www.nationalarchives.gov.uk/doc/open-government-licence/version/3/).
