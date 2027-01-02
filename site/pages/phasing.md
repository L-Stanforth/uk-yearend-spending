---
title: "Phasing: is March above the run rate?"
hide_toc: true
---

```sql fy_options
SELECT DISTINCT fy
FROM yearend.phasing
WHERE mar_m IS NOT NULL
ORDER BY fy DESC
```

```sql department_options
SELECT
    group_code,
    arg_max(department, fy) AS department,
    bool_or(is_named_10) AS is_named_10
FROM yearend.departments
GROUP BY group_code
```

<Dropdown data={fy_options} name=fy value=fy title="Financial year" order="fy desc" defaultValue={fy_options[0]?.fy} /> <Dropdown data={department_options} name=department value=group_code label=department title="Department" order="is_named_10 desc, department" defaultValue="DFT004" /> <Dropdown name=budget title="Control budget"><DropdownOption value=RDEL /><DropdownOption value=CDEL /></Dropdown> <Checkbox name=first_reported title="March as first reported" />

```sql selection
SELECT
    departments.department,
    phasing.fy,
    phasing.control_budget,
    CASE WHEN ${inputs.first_reported} THEN phasing.march_index_first_reported ELSE phasing.march_index END AS march_index,
    CASE WHEN ${inputs.first_reported} THEN phasing.march_index_first_reported_note ELSE phasing.march_index_note END AS note,
    CASE WHEN ${inputs.first_reported} THEN phasing.mar_first_reported_m ELSE phasing.mar_m END AS mar_m,
    CASE WHEN ${inputs.first_reported} THEN phasing.run_rate_first_reported_m ELSE phasing.run_rate_m END AS run_rate_m
FROM yearend.phasing AS phasing
JOIN yearend.departments AS departments
    ON phasing.group_code = departments.group_code
    AND phasing.fy = departments.fy
WHERE phasing.group_code = '${inputs.department.value}'
    AND phasing.fy = '${inputs.fy.value}'
    AND phasing.control_budget = '${inputs.budget.value}'
    AND phasing.cost_type = 'all'
```

```sql answer
SELECT
    CASE
        WHEN march_index IS NOT NULL THEN
            department || '''s March spend'
            || CASE WHEN ${inputs.first_reported} THEN ', as first reported,' ELSE '' END
            || ' was ' || format('{:.2f}', march_index) || '× its April–February average in ' || fy
            || ' (' || control_budget || ': £' || format('{:,.1f}', mar_m) || 'm in March against £'
            || format('{:,.1f}', run_rate_m) || 'm a month).'
        ELSE department || '''s March index for ' || fy || ' (' || control_budget || ') is ' || note || '.'
    END AS sentence
FROM ${selection}
```

<Value data={answer} column=sentence emptySet=pass emptyMessage="No data for this department, year and budget." />

## Monthly controllable spend

```sql monthly_spend
SELECT
    months.month_no,
    months.month,
    [
        phasing.apr_m, phasing.may_m, phasing.jun_m, phasing.jul_m, phasing.aug_m, phasing.sep_m,
        phasing.oct_m, phasing.nov_m, phasing.dec_m, phasing.jan_m, phasing.feb_m, phasing.mar_m
    ][months.month_no] AS spend_m,
    CASE WHEN months.month_no = 12 THEN 'March' ELSE 'April to February' END AS period
FROM yearend.phasing AS phasing
CROSS JOIN (
    VALUES
        (1, 'Apr'), (2, 'May'), (3, 'Jun'), (4, 'Jul'), (5, 'Aug'), (6, 'Sep'),
        (7, 'Oct'), (8, 'Nov'), (9, 'Dec'), (10, 'Jan'), (11, 'Feb'), (12, 'Mar')
) AS months (month_no, month)
WHERE phasing.group_code = '${inputs.department.value}'
    AND phasing.fy = '${inputs.fy.value}'
    AND phasing.control_budget = '${inputs.budget.value}'
    AND phasing.cost_type = 'all'
ORDER BY months.month_no
```

```sql monthly_marks
SELECT
    'Mar' AS month,
    phasing.run_rate_m,
    'Run rate £' || format('{:,.1f}', phasing.run_rate_m) || 'm' AS run_rate_label,
    phasing.mar_first_reported_m,
    'First reported £' || format('{:,.1f}', phasing.mar_first_reported_m) || 'm' AS first_reported_label
FROM yearend.phasing AS phasing
WHERE phasing.group_code = '${inputs.department.value}'
    AND phasing.fy = '${inputs.fy.value}'
    AND phasing.control_budget = '${inputs.budget.value}'
    AND phasing.cost_type = 'all'
```

```sql run_rate_line
SELECT run_rate_m, run_rate_label FROM ${monthly_marks} WHERE run_rate_m IS NOT NULL
```

```sql first_reported_point
SELECT month, mar_first_reported_m, first_reported_label FROM ${monthly_marks} WHERE mar_first_reported_m IS NOT NULL
```

<BarChart
    data={monthly_spend}
    x=month
    y=spend_m
    series=period
    sort=false
    seriesColors={{"April to February": "context", "March": "selected"}}
    yFmt="#,##0"
    yAxisTitle="£m"
    title="Monthly controllable spend, final return, {inputs.fy.value}"
    subtitle="Accruals · £m · controllable spend (DEL excl. non-cash) · source: OSCAR"
    emptySet=pass
    emptyMessage="No monthly data for this selection."
>
    {#if run_rate_line.length > 0}
    <ReferenceLine data={run_rate_line} y=run_rate_m label=run_rate_label hideValue=true labelPosition=aboveStart />
    {/if}
    {#if first_reported_point.length > 0}
    <ReferencePoint data={first_reported_point} x=month y=mar_first_reported_m label=first_reported_label symbol=diamond color=base-content labelPosition=left />
    {/if}
</BarChart>

The bars are the final return. The diamond is March as first reported (return R12), before year-end revisions. The gap between them is K06.

<DataTable data={monthly_spend} rows=12 emptySet=pass emptyMessage="No monthly data for this selection.">
    <Column id=month title="Month" />
    <Column id=spend_m title="Spend £m" fmt="#,##0.0" />
</DataTable>

## Cash vs accruals

```sql cash
SELECT
    fy,
    right(fy, 5) AS fy_short,
    coverage_status,
    is_comparable,
    date_basis,
    k28_coverage,
    k07_cash_march_index,
    k08_cash_april_index,
    k30_accruals_march_index
FROM yearend.cash_comparison
WHERE group_code = '${inputs.department.value}'
ORDER BY fy
```

```sql cash_answer
SELECT
    CASE
        WHEN is_comparable AND k07_cash_march_index IS NOT NULL THEN
            'In ' || fy || ', cash paid in March was ' || format('{:.2f}', k07_cash_march_index) || '× the April–February average, against '
            || coalesce(format('{:.2f}', k30_accruals_march_index) || '× in comparable accruals', 'n/a in accruals')
            || '. April''s cash after the year end was '
            || coalesce(format('{:.2f}', k08_cash_april_index) || '× the average.', 'n/a.')
        WHEN is_comparable THEN 'In ' || fy || ', the cash and accruals compare (K28 ' || format('{:.0f}', 100 * k28_coverage) || '%), but the cash March index is n/a.'
        ELSE 'In ' || fy || ', cash and accruals don''t compare: ' || coverage_status || '.'
    END AS sentence
FROM ${cash}
WHERE fy = '${inputs.fy.value}'
```

<Value data={cash_answer} column=sentence emptySet=pass emptyMessage="This department has no matched £25k cash for this year." />

```sql cash_march_points
SELECT fy_short, 'Accruals (K30)' AS series, k30_accruals_march_index AS march_index
FROM ${cash}
WHERE k30_accruals_march_index IS NOT NULL
UNION ALL
SELECT fy_short, 'Cash (K07)' AS series, k07_cash_march_index AS march_index
FROM ${cash}
WHERE k07_cash_march_index IS NOT NULL
ORDER BY fy_short, series
```

<ScatterPlot
    data={cash_march_points}
    x=fy_short
    y=march_index
    series=series
    xType=category
    sort=false
    seriesColors={{"Accruals (K30)": "accruals", "Cash (K07)": "cash"}}
    yFmt="0.00"
    xAxisTitle="false"
    yAxisTitle="March index"
    pointSize=12
    title="March index, comparable accruals vs cash"
    subtitle="Index, 1.0 = April–February average · matched organisations, non-pay · source: OSCAR and £25k spend files"
    emptySet=pass
    emptyMessage="No year where this department's cash and accruals compare."
>
    <ReferenceLine y=1 label="1.0 = run rate" color=base-content-muted />
</ScatterPlot>

```sql cash_april_points
SELECT fy_short, k08_cash_april_index
FROM ${cash}
WHERE k08_cash_april_index IS NOT NULL
ORDER BY fy_short
```

<ScatterPlot
    data={cash_april_points}
    x=fy_short
    y=k08_cash_april_index
    xType=category
    sort=false
    yFmt="0.00"
    xAxisTitle="false"
    yAxisTitle="April index"
    pointSize=12
    title="Cash paid the April after the year end (K08)"
    subtitle="Cash · index, next April over this year's April–February average · source: £25k spend files"
    emptySet=pass
    emptyMessage="No year with a comparable next April for this department."
>
    <ReferenceLine y=1 label="1.0 = run rate" color=base-content-muted />
</ScatterPlot>

Cash is what the department's own published £25k payments show; accruals are what OSCAR records for the same organisations, non-pay and cash-backed only. A March rush that's an accounting entry shows in accruals but not cash. One that's paid late shows in the next April's cash. The two are drawn only where the £25k payments come to between half and twice the comparable accruals over a full year (K28), so they cover the same spending (ADR 0030). The April chart needs only its own year to pass, because the next year supplies just one month. Both charts' values, the years left out and why, are in the table under [KPIs for the selected department](#kpis-for-the-selected-department). April cash can't tell March's bills paid late from the new year's grants paid up front, so a high April index alone doesn't show a rush. Most departments don't say what date their files use; the table gives each one's basis.

## March index by department and year

```sql heatmap
SELECT
    departments.department,
    phasing.fy,
    right(phasing.fy, 5) AS fy_short,
    CASE WHEN ${inputs.first_reported} THEN phasing.march_index_first_reported ELSE phasing.march_index END AS march_index,
    CASE WHEN ${inputs.first_reported} THEN phasing.march_index_first_reported_note ELSE phasing.march_index_note END AS note,
    CASE WHEN phasing.is_covid_regime THEN 'Yes' ELSE 'No' END AS covid_regime
FROM yearend.phasing AS phasing
JOIN yearend.departments AS departments
    ON phasing.group_code = departments.group_code
    AND phasing.fy = departments.fy
WHERE phasing.is_named_10
    AND phasing.control_budget = '${inputs.budget.value}'
    AND phasing.cost_type = 'all'
ORDER BY departments.department, phasing.fy
```

<Heatmap
    data={heatmap}
    x=fy_short
    y=department
    value=march_index
    valueFmt="0.00"
    colorScale="march-index"
    min=0
    max=2
    nullsZero=false
    title="March index (K03{inputs.first_reported ? 'b' : ''}), named departments, {inputs.budget.value}"
    subtitle="Accruals · index, 1.0 = April–February average · controllable spend · source: OSCAR"
    rightPadding=8
    emptySet=pass
    emptyMessage="No March index for the named departments."
/>

Blue is below 1.0, grey is 1.0 and red is above. The colour scale runs from 0 to 2, so anything beyond 2 is drawn in the darkest red. A blank cell is n/a. 2020-21 and 2021-22 are the COVID regime. There's no 2023-24 column, because HM Treasury hasn't published that year's monthly returns. The table gives every value, and the reason when there isn't one.

<DataTable data={heatmap} rows=20 search=true emptySet=pass emptyMessage="No March index for the named departments.">
    <Column id=department title="Department" />
    <Column id=fy title="FY" />
    <Column id=march_index title="March index" fmt="0.00" />
    <Column id=note title="Note" />
    <Column id=covid_regime title="COVID regime" />
</DataTable>

## Pay control

```sql pay_control
SELECT
    phasing.fy,
    right(phasing.fy, 5) AS fy_short,
    CASE WHEN phasing.cost_type = 'pay' THEN 'Pay' ELSE 'Non-pay' END AS series,
    CASE WHEN ${inputs.first_reported} THEN phasing.march_index_first_reported ELSE phasing.march_index END AS march_index,
    CASE WHEN ${inputs.first_reported} THEN phasing.march_index_first_reported_note ELSE phasing.march_index_note END AS note,
    phasing.is_covid_regime,
    phasing.is_arrears,
    CASE WHEN phasing.is_covid_regime THEN 'Yes' ELSE 'No' END AS covid_regime,
    CASE WHEN phasing.is_arrears THEN 'Yes' ELSE 'No' END AS arrears
FROM yearend.phasing AS phasing
WHERE phasing.group_code = '${inputs.department.value}'
    AND phasing.control_budget = 'RDEL'
    AND phasing.cost_type IN ('pay', 'non-pay')
ORDER BY phasing.fy, series DESC
```

```sql covid_band
SELECT min(fy_short) AS fy_from, max(fy_short) AS fy_to
FROM ${pay_control}
WHERE is_covid_regime
HAVING count(*) > 0
```

```sql arrears_years
SELECT DISTINCT fy_short, 'In arrears' AS label
FROM ${pay_control}
WHERE is_arrears
```

<ScatterPlot
    data={pay_control}
    x=fy_short
    y=march_index
    series=series
    xType=category
    sort=false
    seriesColors={{"Pay": "pay", "Non-pay": "nonpay"}}
    yFmt="0.00"
    xAxisTitle="false"
    yAxisTitle="March index"
    pointSize=12
    title="Pay vs non-pay March index (K31{inputs.first_reported ? 'b' : ''}, K32{inputs.first_reported ? 'b' : ''})"
    subtitle="Accruals · index, 1.0 = April–February average · RDEL controllable spend · source: OSCAR"
    emptySet=pass
    emptyMessage="No RDEL pay and non-pay data for this department."
>
    <ReferenceLine y=1 label="1.0 = run rate" color=base-content-muted />
    {#if covid_band.length > 0}
    <ReferenceArea data={covid_band} xMin=fy_from xMax=fy_to label="COVID regime" color=base-content-muted opacity=0.3 />
    {/if}
    {#if arrears_years.length > 0}
    <ReferenceLine data={arrears_years} x=fy_short label=label color=base-content-muted />
    {/if}
</ScatterPlot>

Pay is RDEL staff costs. A missing dot is n/a; the table says why. Pay can't be rushed, so it works as a control. Year-end accounting that lifts pay and non-pay alike leaves no gap between the dots. A non-pay dot well above the pay dot (K33 > 0) is spending that rose in March beyond what pay shows. That might be extra spending, or year-end accruals that pay doesn't have. The data on this page can't tell them apart. In an arrears year the department's March wasn't in R12, so its first-reported indices are n/a.

<DataTable data={pay_control} rows=20 emptySet=pass emptyMessage="No RDEL pay and non-pay data for this department.">
    <Column id=fy title="FY" />
    <Column id=series title="Slice" />
    <Column id=march_index title="March index" fmt="0.00" />
    <Column id=note title="Note" />
    <Column id=covid_regime title="COVID regime" />
    <Column id=arrears title="In arrears" />
</DataTable>

## KPIs for the selected department

```sql kpis
SELECT
    fy,
    max(march_index) FILTER (WHERE control_budget = '${inputs.budget.value}' AND cost_type = 'all') AS k03,
    max(march_index_first_reported) FILTER (WHERE control_budget = '${inputs.budget.value}' AND cost_type = 'all') AS k03b,
    max(march_excess_m) FILTER (WHERE control_budget = '${inputs.budget.value}' AND cost_type = 'all') AS k04_m,
    max(march_share) FILTER (WHERE control_budget = '${inputs.budget.value}' AND cost_type = 'all') AS k05,
    max(march_revision_share) FILTER (WHERE control_budget = '${inputs.budget.value}' AND cost_type = 'all') AS k06,
    max(march_index) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'pay') AS k31,
    max(march_index_first_reported) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'pay') AS k31b,
    max(march_index) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'non-pay') AS k32,
    max(march_index_first_reported) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'non-pay') AS k32b,
    max(non_pay_specific_march_excess) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'all') AS k33,
    max(non_pay_specific_march_excess_first_reported) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'all') AS k33b,
    max(march_revision_share) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'pay') AS k06_pay,
    max(march_revision_share) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'non-pay') AS k06_non_pay,
    max(period_0_share) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'all') AS k37,
    CASE WHEN bool_or(is_arrears) THEN 'Yes' ELSE 'No' END AS arrears,
    CASE WHEN bool_or(is_covid_regime) THEN 'Yes' ELSE 'No' END AS covid_regime,
    concat_ws('; ',
        'K03 ' || max(march_index_note) FILTER (WHERE control_budget = '${inputs.budget.value}' AND cost_type = 'all'),
        'K03b ' || max(march_index_first_reported_note) FILTER (WHERE control_budget = '${inputs.budget.value}' AND cost_type = 'all'),
        'K31 ' || max(march_index_note) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'pay'),
        'K31b ' || max(march_index_first_reported_note) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'pay'),
        'K32 ' || max(march_index_note) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'non-pay'),
        'K32b ' || max(march_index_first_reported_note) FILTER (WHERE control_budget = 'RDEL' AND cost_type = 'non-pay')
    ) AS notes
FROM yearend.phasing
WHERE group_code = '${inputs.department.value}'
GROUP BY fy
ORDER BY fy
```

```sql kpis_with_cash
SELECT
    kpis.*,
    cash.k07_cash_march_index AS k07,
    cash.k08_cash_april_index AS k08,
    cash.k28_coverage AS k28,
    cash.k30_accruals_march_index AS k30,
    cash.coverage_status,
    cash.date_basis
FROM ${kpis} AS kpis
LEFT JOIN ${cash} AS cash
    ON kpis.fy = cash.fy
ORDER BY kpis.fy
```

K03 to K06 follow the budget filter. K31 to K33, the K06 pay and non-pay split and K37 are on the RDEL slice whatever the filter says. K37 is shown for OSCAR I years only (to 2021-22). K07, K08, K28 and K30 are cash against comparable accruals, RDEL plus CDEL, whatever the budget filter says.

<DataTable data={kpis_with_cash} rows=20 emptySet=pass emptyMessage="No KPIs for this department.">
    <Column id=fy title="FY" />
    <Column id=k03 title="K03 March index" fmt="0.00" />
    <Column id=k03b title="K03b first-reported" fmt="0.00" />
    <Column id=k04_m title="K04 March excess £m" fmt="#,##0.0" />
    <Column id=k05 title="K05 March share" fmt="0.0%" />
    <Column id=k06 title="K06 revision share" fmt="0.0%" />
    <Column id=k31 title="K31 pay" fmt="0.00" />
    <Column id=k31b title="K31b pay, first-reported" fmt="0.00" />
    <Column id=k32 title="K32 non-pay" fmt="0.00" />
    <Column id=k32b title="K32b non-pay, first-reported" fmt="0.00" />
    <Column id=k33 title="K33 non-pay minus pay" fmt="0.00" />
    <Column id=k33b title="K33b first-reported" fmt="0.00" />
    <Column id=k06_pay title="K06 pay" fmt="0.0%" />
    <Column id=k06_non_pay title="K06 non-pay" fmt="0.0%" />
    <Column id=k37 title="K37 Period 0 share" fmt="0.0%" />
    <Column id=k07 title="K07 cash March index" fmt="0.00" />
    <Column id=k08 title="K08 cash April index" fmt="0.00" />
    <Column id=k28 title="K28 cash coverage" fmt="0%" />
    <Column id=k30 title="K30 accruals March index" fmt="0.00" />
    <Column id=coverage_status title="Cash vs accruals" />
    <Column id=date_basis title="£25k date basis" />
    <Column id=arrears title="In arrears" />
    <Column id=covid_regime title="COVID regime" />
    <Column id=notes title="Notes" wrap=true />
</DataTable>

The definitions are in docs/design/03-kpi-definitions.md. How the numbers were checked is on [Data and method](/data-and-method).

Data release: <Value data={release} column=tag />

```sql release
SELECT tag FROM yearend.release
```
