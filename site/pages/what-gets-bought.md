---
title: What gets bought in March?
hide_toc: true
---

This page is on a cash basis: departments' published payments over £25,000 to private and third sector suppliers. It shows categories and counts only, never supplier names (ADR 0007, ADR 0031). A department-year counts only when its files cover all twelve months.

```sql fy_options
SELECT DISTINCT fy
FROM yearend.march_detail
WHERE group_code = 'all'
ORDER BY fy DESC
```

```sql department_options
SELECT 'all' AS group_code, 'All named departments' AS department, 0 AS sort_order
UNION ALL
SELECT group_code, arg_max(department, fy), 1
FROM yearend.departments
WHERE is_named_10
GROUP BY group_code
```

<Dropdown data={fy_options} name=fy value=fy title="Financial year" order="fy desc" defaultValue={fy_options[0]?.fy} /> <Dropdown data={department_options} name=department value=group_code label=department title="Department" order="sort_order, department" defaultValue="all" />

```sql categories
SELECT
    category,
    display_order,
    march_m,
    run_rate_m,
    k20_march_index,
    march_excess_m,
    total_march_excess_m,
    k20_contribution,
    large_payments_march,
    large_payments_apr_feb,
    CASE WHEN march_excess_m >= 0 THEN 'Rose in March' ELSE 'Fell in March' END AS direction
FROM yearend.march_detail
WHERE group_code = '${inputs.department.value}'
    AND fy = '${inputs.fy.value}'
    AND is_complete_year
ORDER BY k20_contribution DESC NULLS LAST, display_order
```

```sql answer
WITH selected AS (
    SELECT CASE WHEN group_code = 'all' THEN 'the named departments' ELSE department END AS department
    FROM ${department_options}
    WHERE group_code = '${inputs.department.value}'
),

totals AS (
    SELECT max(total_march_excess_m) AS total_march_excess_m
    FROM ${categories}
),

parts AS (
    SELECT string_agg(category || ' ' || format('{:.0f}', 100 * k20_contribution) || '%', ', ' ORDER BY k20_contribution DESC) AS largest
    FROM (
        SELECT category, k20_contribution
        FROM ${categories}
        WHERE k20_contribution > 0
        ORDER BY k20_contribution DESC
        LIMIT 3
    )
)

SELECT
    CASE
        WHEN totals.total_march_excess_m IS NULL
            THEN 'There''s no complete year of £25k files for ' || selected.department || ' in ${inputs.fy.value}, so there''s no March excess to break down.'
        WHEN totals.total_march_excess_m <= 0
            THEN 'In March ${inputs.fy.value}, ' || selected.department || ' paid private and third sector suppliers £'
                || format('{:,.0f}', -totals.total_march_excess_m) || 'm less than in an average April–February month, so there''s no March excess to break down.'
        ELSE 'In March ${inputs.fy.value}, ' || selected.department || ' paid private and third sector suppliers £'
            || format('{:,.0f}', totals.total_march_excess_m) || 'm more than in an average April–February month. The largest parts: ' || parts.largest || '.'
    END AS sentence
FROM selected
CROSS JOIN totals
CROSS JOIN parts
```

<div class="text-xl font-semibold mt-4 mb-6"><Value data={answer} column=sentence emptySet=pass emptyMessage="No £25k data for this selection." /></div>

## Contribution to the March excess

```sql contribution
SELECT category, k20_contribution, direction
FROM ${categories}
WHERE k20_contribution IS NOT NULL
ORDER BY k20_contribution DESC
```


<!-- leftPadding: ECharts measures labels before the Inter font loads, so without it the longest loses a letter -->
<BarChart
    data={contribution}
    x=category
    y=k20_contribution
    series=direction
    swapXY=true
    leftPadding=25
    sort=false
    seriesColors={{"Rose in March": "rose", "Fell in March": "fell"}}
    yFmt="0%"
    yAxisTitle="Share of the March excess"
    title="Contribution to the March excess by category (K20), {inputs.fy.value}"
    subtitle="Cash · share · category March less its run rate, over the total · private and third sector · source: £25k spend files"
    emptySet=pass
    emptyMessage="No March excess to break down for this selection."
/>

Each bar is a category's March spend less its April–February average, as a share of the total March excess. The bars add up to 100%. A category that fell in March goes left of zero and makes the others add up to more.

## Large payments and payments to public bodies

```sql k22
SELECT
    sum(large_payments_march) AS march,
    sum(large_payments_apr_feb) / 11.0 AS monthly_average
FROM ${categories}
HAVING count(*) > 0
```

```sql k19
SELECT
    sum(transfers.amount_m) FILTER (WHERE transfers.fiscal_month = 12) AS march_m,
    sum(transfers.amount_m) FILTER (WHERE transfers.fiscal_month BETWEEN 1 AND 11) / 11 AS monthly_average_m
FROM yearend.transfers AS transfers
JOIN yearend.data_quality AS quality
    ON transfers.group_code = quality.group_code
    AND transfers.fy = quality.fy
WHERE transfers.is_public_sector
    AND quality.k23_coverage = 1
    AND transfers.fy = '${inputs.fy.value}'
    AND ('${inputs.department.value}' = 'all' OR transfers.group_code = '${inputs.department.value}')
HAVING count(*) > 0
```

<BigValue data={k22} emptySet=pass emptyMessage="n/a" value=march title="Payments of £1m or more in March (K22)" fmt="#,##0" comparison=monthly_average comparisonTitle="a month April–February" comparisonFmt="#,##0" comparisonDelta=false />
<BigValue data={k19} emptySet=pass emptyMessage="n/a" value=march_m title="Paid to public bodies in March, £m (K19)" fmt="#,##0" comparison=monthly_average_m comparisonTitle="£m a month April–February" comparisonFmt="#,##0" comparisonDelta=false />

Large payments are private and third sector lines of £1m or more. Payments to public bodies (local government and schools, the NHS, other central and public bodies) are transfers, not purchases, so they're kept out of the categories and shown here instead.

## Supplier concentration

```sql concentration
SELECT
    options.department,
    -- Short labels, so the chart's axis can show them; the table has the full names
    CASE concentration.scope
        WHEN 'all' THEN 'All'
        WHEN 'CAB010' THEN 'CO'
        WHEN 'DFE022' THEN 'DfE'
        WHEN 'DFT004' THEN 'DfT'
        WHEN 'DOH033' THEN 'DHSC'
        WHEN 'DWP032' THEN 'DWP'
        WHEN 'HMR041' THEN 'HMRC'
        WHEN 'HMT087' THEN 'HMT'
        WHEN 'HOF034' THEN 'HO'
        WHEN 'MOD017' THEN 'MoD'
        WHEN 'MOJ047' THEN 'MoJ'
        ELSE concentration.scope
    END AS short_name,
    concentration.hhi_march,
    concentration.hhi_apr_feb_mean,
    concentration.k21_delta_hhi,
    concentration.hhi_apr_feb_pooled,
    concentration.suppliers_march,
    concentration.suppliers_apr_feb_mean,
    concentration.k25_classified_share
FROM yearend.concentration AS concentration
JOIN ${department_options} AS options
    ON concentration.scope = options.group_code
WHERE concentration.fy = '${inputs.fy.value}'
ORDER BY concentration.scope = 'all' DESC, department
```

```sql concentration_points
SELECT short_name, 'March' AS series, hhi_march AS hhi
FROM ${concentration}
UNION ALL
SELECT short_name, 'Typical month' AS series, hhi_apr_feb_mean AS hhi
FROM ${concentration}
```

<ScatterPlot
    data={concentration_points}
    x=short_name
    y=hhi
    series=series
    xType=category
    sort=false
    seriesColors={{"March": "selected", "Typical month": "context"}}
    yFmt="#,##0"
    xAxisTitle="false"
    yAxisTitle="HHI"
    pointSize=12
    title="Supplier concentration, March vs a typical month (K21), {inputs.fy.value}"
    subtitle="Cash · HHI, 0 to 10,000 · normalised private and third sector suppliers · source: £25k spend files"
    emptySet=pass
    emptyMessage="No department has a complete year of £25k files in this year."
/>

The HHI is the sum of each supplier's squared share of the month's spend, times 10,000: near 0 when spend is spread over many suppliers, 10,000 when it all goes to one. A typical month is the average of the eleven April–February monthly HHIs. Eleven months pooled always look less concentrated, because they hold more suppliers, so they aren't the comparison; the table keeps that figure too. A March dot below the grey one means March's extra spend went to more suppliers, not a few. Classification coverage (K25) is the share of £25k value with a named supplier and a recipient sector, so a reader can judge how far the HHI covers.

<DataTable data={concentration} rows=12 emptySet=pass emptyMessage="No department has a complete year of £25k files in this year.">
    <Column id=short_name title="Label" />
    <Column id=department title="Department" />
    <Column id=hhi_march title="HHI March" fmt="#,##0" />
    <Column id=hhi_apr_feb_mean title="HHI typical month" fmt="#,##0" />
    <Column id=k21_delta_hhi title="K21 change" fmt="+#,##0;-#,##0" />
    <Column id=hhi_apr_feb_pooled title="HHI April–February pooled" fmt="#,##0" />
    <Column id=suppliers_march title="Suppliers in March" fmt="#,##0" />
    <Column id=suppliers_apr_feb_mean title="Suppliers a month" fmt="#,##0" />
    <Column id=k25_classified_share title="K25 coverage" fmt="0.0%" />
</DataTable>

## Categories

<DataTable data={categories} rows=20 emptySet=pass emptyMessage="No complete year of £25k files for this selection.">
    <Column id=category title="Category" />
    <Column id=march_m title="March £m" fmt="#,##0.0" />
    <Column id=run_rate_m title="April–February average £m" fmt="#,##0.0" />
    <Column id=k20_march_index title="K20 March index" fmt="0.00" />
    <Column id=march_excess_m title="March excess £m" fmt="#,##0.0" />
    <Column id=k20_contribution title="K20 contribution" fmt="0%" />
    <Column id=large_payments_march title="£1m+ payments in March" fmt="#,##0" />
    <Column id=large_payments_apr_feb title="£1m+ payments April–February" fmt="#,##0" />
</DataTable>

Categories come from each department's own expense types: the ones that make up 95% of its private-sector value were reviewed by hand, and keyword rules sort the rest. *Other* is spending that fits no category; *unmapped* is spending no rule recognised. The March index is n/a when March or the average is zero or less. For all named departments together, March, the average and the index count only the departments where the category's index is defined; the excess, the contribution and the £1m+ payments count every department, so the excess can differ from March less the average.

The definitions are in docs/design/03-kpi-definitions.md. How the numbers were checked is on [Data and method](/data-and-method).

Data release: <Value data={release} column=tag />

```sql release
SELECT tag FROM yearend.release
```
