---
title: Do UK departments rush to spend before 31 March?
hide_toc: true
---

This site looks at whether UK central government departments spend more in March, the last month of the financial year, and whether their own forecasts see it coming. It uses HM Treasury's OSCAR data for 2016-17 to 2025-26. The figures on this page pool the 10 named departments; the other pages break them down.

```sql fy_options
SELECT DISTINCT fy
FROM yearend.phasing
WHERE mar_m IS NOT NULL
ORDER BY fy DESC
```

<Dropdown data={fy_options} name=fy value=fy title="Financial year" order="fy desc" defaultValue={fy_options[0]?.fy} /> <Dropdown name=budget title="Control budget"><DropdownOption value=RDEL /><DropdownOption value=CDEL /></Dropdown>

```sql pooled_march
SELECT
    fy,
    make_date(left(fy, 4)::INTEGER, 4, 1) AS fy_start,
    march_index,
    march_excess_m,
    departments,
    is_covid_regime,
    CASE WHEN is_covid_regime THEN 'Yes' ELSE 'No' END AS covid_regime
FROM yearend.phasing_pooled
WHERE control_budget = '${inputs.budget.value}'
ORDER BY fy
```

```sql hero
SELECT
    'In March ' || (left(fy, 4)::INTEGER + 1) || ', the named departments spent ' || format('{:.2f}', march_index)
    || '× a normal month' AS headline,
    '£' || format('{:,.1f}', march_excess_m / 1e3) || 'bn above their April–February run rate · ' || '${inputs.budget.value}'
    || ' · accruals · ' || departments::INTEGER || ' departments with a March index'
    || CASE WHEN is_covid_regime THEN ' · COVID regime' ELSE '' END AS basis
FROM ${pooled_march}
WHERE fy = '${inputs.fy.value}'
```

<div class="text-2xl font-semibold mt-6"><Value data={hero} column=headline emptySet=pass emptyMessage="No March data for this year." /></div>
<div class="text-sm text-base-content-muted mb-6"><Value data={hero} column=basis emptySet=pass emptyMessage="" /></div>

```sql k03_tile
SELECT
    fy_start,
    march_index,
    -- Only against the year just before: 2023-24 has no monthly returns, so 2024-25 has no comparison
    CASE
        WHEN lag(fy_start) OVER (ORDER BY fy) = fy_start - INTERVAL 1 YEAR
            THEN march_index - lag(march_index) OVER (ORDER BY fy)
    END AS change
FROM ${pooled_march}
ORDER BY fy = '${inputs.fy.value}' DESC, fy
```

```sql k11_tile
-- The latest year with Plans first
SELECT
    make_date(left(fy, 4)::INTEGER, 4, 1) AS fy_start,
    fy,
    underspend_share
FROM yearend.budget_pooled
WHERE control_budget = '${inputs.budget.value}'
ORDER BY fy DESC
```

```sql k21_tile
-- The selected year first; all named departments with a complete year of £25k files
SELECT
    make_date(left(fy, 4)::INTEGER, 4, 1) AS fy_start,
    fy,
    k21_delta_hhi
FROM yearend.concentration
WHERE scope = 'all'
ORDER BY fy = '${inputs.fy.value}' DESC, fy
```

```sql k16_tile
SELECT bias, mape, department_years
FROM yearend.forecast_funnel
WHERE pool = 'named_10'
    AND control_budget = '${inputs.budget.value}'
    AND horizon_months = 6
```

<BigValue data={k03_tile} emptySet=pass emptyMessage="n/a" value=march_index title="March index (K03), {inputs.fy.value}" fmt="0.00" sparkline=fy_start comparison=change comparisonTitle="vs year before" comparisonFmt="+0.00;-0.00" sparklineColor=selected />
<BigValue data={k11_tile} emptySet=pass emptyMessage="n/a" value=underspend_share title="Underspend (K11 %), {k11_tile[0]?.fy} †" fmt="0.0%" sparkline=fy_start sparklineColor=selected />
<BigValue data={k16_tile} emptySet=pass emptyMessage="n/a" value=bias title="Forecast bias 6 months out (K16)" fmt="+0.0%;-0.0%" comparison=mape comparisonTitle="mean absolute error" comparisonFmt="0.0%" comparisonDelta=false />
<BigValue data={k21_tile} emptySet=pass emptyMessage="n/a" value=k21_delta_hhi title="March supplier concentration (K21), {k21_tile[0]?.fy}" fmt="+#,##0;-#,##0" sparkline=fy_start sparklineColor=selected />

The March index is March over the April–February average (1.0 = a normal month), and the tile's line runs across the years. † HM Treasury hasn't published Plans since 2021-22, so the underspend shows the latest year with Plans, whatever the year filter says. Forecast bias above zero means forecasts six months out were higher than what was spent, over all years with returns. March supplier concentration is March's HHI less a typical month's, on the departments' £25k payments to private and third sector suppliers: below zero, March's extra spend went to more suppliers, not fewer ([what gets bought](/what-gets-bought)).

## March index by year

<LineChart
    data={pooled_march}
    x=fy
    y=march_index
    sort=false
    lineColor=selected
    markerColor=selected
    markers=true
    yFmt="0.00"
    yAxisTitle="March index"
    title="March index (K03), named departments pooled, {inputs.budget.value}"
    subtitle="Accruals · index, 1.0 = April–February average · controllable spend · source: OSCAR"
    emptySet=pass
    emptyMessage="No March data."
>
    <ReferenceLine y=1 label="1.0 = run rate" hideValue=true labelPosition=belowStart color=base-content-muted />
    <ReferenceArea xMin="2020-21" xMax="2021-22" label="COVID regime" color=base-content-muted opacity=0.3 />
</LineChart>

<DataTable data={pooled_march} rows=10 emptySet=pass emptyMessage="No March data.">
    <Column id=fy title="FY" />
    <Column id=march_index title="K03 March index" fmt="0.00" />
    <Column id=march_excess_m title="K04 March excess £m" fmt="#,##0" />
    <Column id=departments title="Departments with an index" fmt="0" />
    <Column id=covid_regime title="COVID regime" />
</DataTable>

The pooled index is the named departments' total March over their total run rate, where each department's index is defined. There's no 2023-24 point: HM Treasury hasn't published that year's monthly returns.

## March index by department, {inputs.fy.value}

```sql by_department
SELECT
    departments.department,
    phasing.march_index,
    phasing.march_index_note AS note
FROM yearend.phasing AS phasing
JOIN yearend.departments AS departments
    ON phasing.group_code = departments.group_code
    AND phasing.fy = departments.fy
WHERE phasing.is_named_10
    AND phasing.fy = '${inputs.fy.value}'
    AND phasing.control_budget = '${inputs.budget.value}'
    AND phasing.cost_type = 'all'
ORDER BY phasing.march_index DESC NULLS LAST
```

<!-- leftPadding: ECharts measures labels before the Inter font loads, so without it the longest loses a letter -->
<BarChart
    data={by_department}
    x=department
    y=march_index
    swapXY=true
    leftPadding=25
    sort=false
    fillColor=selected
    yFmt="0.00"
    yAxisTitle="March index"
    title="March index (K03) by department, {inputs.budget.value}, {inputs.fy.value}"
    subtitle="Accruals · index, 1.0 = April–February average · controllable spend · source: OSCAR"
    emptySet=pass
    emptyMessage="No March data for this year."
>
    <ReferenceLine y=1 label="1.0" hideValue=true labelPosition=belowEnd color=base-content-muted />
</BarChart>

<DataTable data={by_department} rows=10 emptySet=pass emptyMessage="No March data for this year.">
    <Column id=department title="Department" />
    <Column id=march_index title="March index" fmt="0.00" />
    <Column id=note title="Note" />
</DataTable>

## What this means

```sql meaning
WITH spike AS (
    SELECT
        max(spike_test_outcome) FILTER (WHERE variant = 'headline') AS headline_outcome,
        max(spike_test_outcome) FILTER (WHERE variant = 'without_dhsc_and_dfe') AS without_outcome
    FROM yearend.spike_test
    WHERE group_code = 'all'
),

budget AS (
    SELECT
        min(underspend_share) AS low,
        max(underspend_share) AS high
    FROM yearend.budget_pooled
    WHERE control_budget = 'RDEL'
        AND fy < '2020-21'
),

forecast AS (
    SELECT bias
    FROM yearend.forecast_funnel
    WHERE pool = 'named_10'
        AND control_budget = 'RDEL'
        AND horizon_months = 6
),

wording AS (
    SELECT wording
    FROM yearend.wording_rule
    WHERE variant = 'headline'
)

SELECT
    'Phasing: March spending is above the April–February average, but the spike test reads it as '
    || lower(spike.headline_outcome) || ': non-pay rises in March much as pay does, which points to year-end accounting. '
    || 'The result isn''t robust: without DHSC and DfE it reads as ' || lower(spike.without_outcome) || '.' AS phasing,
    'Budget vs actual: before COVID the named departments'' RDEL underspend was '
    || format('{:.1f}', 100 * budget.low) || '% to ' || format('{:.1f}', 100 * budget.high)
    || '% of their final plans, after carry-forward.' AS budget,
    'Forecasts: six months out, RDEL forecasts were ' || format('{:.1f}', 100 * abs(forecast.bias))
    || CASE WHEN forecast.bias >= 0 THEN '% above' ELSE '% below' END
    || ' what departments spent, and a department expecting an underspend above its carry-forward limit in December '
    || 'had no larger March excess than the rest, so the excess is ' || wording.wording || '.' AS forecasts
FROM spike
CROSS JOIN budget
CROSS JOIN forecast
CROSS JOIN wording
```

- <Value data={meaning} column=phasing emptySet=pass emptyMessage="" /> <a href="/phasing">Phasing</a>
- <Value data={meaning} column=budget emptySet=pass emptyMessage="" /> <a href="/budget-vs-actual">Budget vs actual</a>
- <Value data={meaning} column=forecasts emptySet=pass emptyMessage="" /> <a href="/forecast-accuracy">Forecast accuracy</a>

How the numbers were checked, the spike test and the method notes are on [Data and method](/data-and-method). What the March excess buys, from departments' £25k payments, is on [What gets bought in March](/what-gets-bought).

Data release: <Value data={release} column=tag />

```sql release
SELECT tag FROM yearend.release
```
