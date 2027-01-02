---
title: "Forecast accuracy: did forecasts see it coming?"
hide_toc: true
---

```sql fy_options
SELECT DISTINCT fy
FROM yearend.forecast_accuracy
ORDER BY fy DESC
```

```sql department_options
SELECT
    forecasts.group_code,
    arg_max(departments.department, forecasts.fy) AS department,
    bool_or(forecasts.is_named_10) AS is_named_10
FROM (SELECT DISTINCT group_code, fy, is_named_10 FROM yearend.forecast_accuracy) AS forecasts
JOIN yearend.departments AS departments
    ON forecasts.group_code = departments.group_code
    AND forecasts.fy = departments.fy
GROUP BY forecasts.group_code
```

```sql selected_department
SELECT arg_max(department, fy) AS department
FROM yearend.departments
WHERE group_code = '${inputs.department.value}'
```

<Dropdown data={fy_options} name=fy value=fy title="Financial year" order="fy desc" defaultValue={fy_options[0]?.fy} /> <Dropdown data={department_options} name=department value=group_code label=department title="Department" order="is_named_10 desc, department" defaultValue="DFT004" /> <Dropdown name=budget title="Control budget"><DropdownOption value=RDEL /><DropdownOption value=CDEL /></Dropdown>

```sql answer
SELECT
    'Six months before the year end (return R6), the named departments'' ' || '${inputs.budget.value}'
    || ' forecasts were ' || format('{:.1f}', 100 * abs(bias))
    || CASE WHEN bias >= 0 THEN '% above' ELSE '% below' END
    || ' what they went on to spend, on average, and ' || format('{:.1f}', 100 * mape)
    || '% off either way (' || department_years::INTEGER || ' department-years).' AS sentence
FROM yearend.forecast_funnel
WHERE pool = 'named_10'
    AND control_budget = '${inputs.budget.value}'
    AND horizon_months = 6
```

<Value data={answer} column=sentence emptySet=pass emptyMessage="No forecast data for this control budget." />

All figures are accruals. A forecast here is a monthly return's full-year controllable spend (months 1 to 12, actuals to date plus forecasts). Each is compared with the final return (R13). The returns run from 2016-17; 2023-24 isn't published.

## Forecast funnel

```sql funnel
SELECT
    horizon_months,
    CASE WHEN pool = 'named_10' THEN 'Named departments' ELSE '${selected_department[0]?.department}' END AS series,
    bias,
    mape,
    department_years
FROM yearend.forecast_funnel
WHERE control_budget = '${inputs.budget.value}'
    AND (pool = 'named_10' OR (pool = 'group' AND group_code = '${inputs.department.value}'))
ORDER BY horizon_months DESC, series
```

<Grid cols=2>

<LineChart
    data={funnel}
    x=horizon_months
    y=bias
    series=series
    sort=false
    xType=category
    seriesColors={{[selected_department[0]?.department]: "selected", "Named departments": "context"}}
    yFmt="0.0%"
    xAxisTitle="Months before year end"
    yAxisTitle="Mean error"
    markers=true
    title="Bias by horizon (K16), {inputs.budget.value}"
    subtitle="Mean of (forecast − final) / final · OSCAR"
    emptySet=pass
    emptyMessage="No forecasts for this department."
>
    <ReferenceLine y=0 color=base-content-muted />
</LineChart>

<LineChart
    data={funnel}
    x=horizon_months
    y=mape
    series=series
    sort=false
    xType=category
    seriesColors={{[selected_department[0]?.department]: "selected", "Named departments": "context"}}
    yFmt="0.0%"
    xAxisTitle="Months before year end"
    yAxisTitle="Mean absolute error"
    markers=true
    title="Accuracy by horizon (K16 MAPE), {inputs.budget.value}"
    subtitle="Mean of |forecast − final| / final · OSCAR"
    emptySet=pass
    emptyMessage="No forecasts for this department."
>
    <ReferenceLine y=0 color=base-content-muted />
</LineChart>

</Grid>

Above zero means the forecast was higher than what was spent. Each point averages department-years at the same distance from the year end, where the final spend is at least £100m; the table gives n for every point. A single department has at most nine years per point, so its line is noisier.

<DataTable data={funnel} rows=13 emptySet=pass emptyMessage="No forecasts for this department.">
    <Column id=horizon_months title="Months before year end" />
    <Column id=series title="Series" />
    <Column id=bias title="Bias" fmt="0.0%" />
    <Column id=mape title="MAPE" fmt="0.0%" />
    <Column id=department_years title="n (department-years)" />
</DataTable>

## Forecast path, {inputs.fy.value}

```sql path
SELECT
    return_no,
    return_label,
    forecast_m,
    actual_m,
    forecast_underspend_m,
    error_share,
    CASE
        WHEN is_implausible THEN 'n/a: implausible return'
        WHEN is_null_return THEN 'n/a: missing return'
    END AS note
FROM yearend.forecast_accuracy
WHERE group_code = '${inputs.department.value}'
    AND fy = '${inputs.fy.value}'
    AND control_budget = '${inputs.budget.value}'
ORDER BY return_no
```

```sql path_final
SELECT DISTINCT actual_m, 'Final return £' || format('{:,.0f}', actual_m) || 'm' AS label
FROM ${path}
WHERE actual_m IS NOT NULL
```

```sql path_limit
SELECT
    budget.carry_forward_limit_m,
    'Carry-forward limit £' || format('{:,.0f}', budget.carry_forward_limit_m) || 'm' AS label
FROM yearend.budget_outturn AS budget
WHERE budget.group_code = '${inputs.department.value}'
    AND budget.fy = '${inputs.fy.value}'
    AND budget.control_budget = '${inputs.budget.value}'
    AND budget.carry_forward_limit_m IS NOT NULL
```

```sql has_underspend
SELECT 1 AS present FROM ${path} WHERE forecast_underspend_m IS NOT NULL LIMIT 1
```

<Grid cols=2>

<LineChart
    data={path}
    x=return_label
    y=forecast_m
    sort=false
    xType=category
    lineColor=selected
    markerColor=selected
    yFmt="#,##0"
    yAxisTitle="£m"
    markers=true
    title="Full-year forecast by return (K14)"
    subtitle="£m · controllable spend · OSCAR"
    emptySet=pass
    emptyMessage="No forecasts for this department, year and budget."
>
    {#if path_final.length > 0}
    <ReferenceLine data={path_final} y=actual_m label=label hideValue=true labelPosition=belowEnd />
    {/if}
    <ReferenceLine x="R8" label="December (r_SE)" hideValue=true labelPosition=aboveStart />
</LineChart>

{#if has_underspend.length > 0}

<LineChart
    data={path}
    x=return_label
    y=forecast_underspend_m
    sort=false
    xType=category
    lineColor=selected
    markerColor=selected
    yFmt="#,##0"
    yAxisTitle="£m"
    markers=true
    title="Expected underspend by return (K17)"
    subtitle="£m · final plan less forecast · OSCAR"
    emptySet=pass
    emptyMessage="No expected underspend for this department, year and budget."
>
    <ReferenceLine y=0 color=base-content-muted />
    {#if path_limit.length > 0}
    <ReferenceLine data={path_limit} y=carry_forward_limit_m label=label hideValue=true labelPosition=aboveEnd />
    {/if}
    <ReferenceLine x="R8" label="December (r_SE)" hideValue=true labelPosition=aboveStart />
</LineChart>

{:else}

> Expected underspend (K17) needs a final plan, so it's shown for 2016-17 to 2021-22 only, and not where the plan missed its benchmark.

{/if}

</Grid>

R8, the December return, is the last forecast before the Supplementary Estimates, when departments say how much to carry forward. Above the limit line, a department expected to underspend by more than it could carry forward: the position where "spend it or lose it" would bite. K17 is on the control-total basis (the plan includes items like depreciation that controllable spend leaves out), so it isn't the gap between the left chart and the plan.

<DataTable data={path} rows=13 emptySet=pass emptyMessage="No forecasts for this department, year and budget.">
    <Column id=return_label title="Return" />
    <Column id=forecast_m title="K14 forecast £m" fmt="#,##0" />
    <Column id=actual_m title="Final £m" fmt="#,##0" />
    <Column id=error_share title="K15 error" fmt="0.0%" />
    <Column id=forecast_underspend_m title="K17 expected underspend £m" fmt="#,##0" />
    <Column id=note title="Note" />
</DataTable>

## Was the March spike foreseen at the December deadline?

```sql linking
SELECT
    departments.department,
    phasing.fy,
    phasing.late_spend_up_share,
    phasing.march_index,
    CASE
        WHEN position.is_above_limit THEN 'Expected underspend above the limit'
        WHEN NOT position.is_above_limit THEN 'At or below the limit'
        ELSE 'No comparison'
    END AS position,
    phasing.group_code = '${inputs.department.value}' AS is_selected_department,
    CASE WHEN phasing.group_code = '${inputs.department.value}' AND phasing.fy = '${inputs.fy.value}'
        THEN departments.department || ' ' || phasing.fy END AS selected_label
FROM yearend.phasing AS phasing
JOIN yearend.departments AS departments
    ON phasing.group_code = departments.group_code
    AND phasing.fy = departments.fy
LEFT JOIN yearend.carry_forward_position AS position
    ON phasing.group_code = position.group_code
    AND phasing.fy = position.fy
    AND phasing.control_budget = 'RDEL'
WHERE phasing.is_named_10
    AND phasing.control_budget = '${inputs.budget.value}'
    AND phasing.cost_type = 'all'
    AND phasing.late_spend_up_share IS NOT NULL
    AND phasing.march_index IS NOT NULL
ORDER BY position, departments.department, phasing.fy
```

```sql fit
SELECT
    corr(late_spend_up_share, march_index) AS r,
    count(*) AS n,
    min(late_spend_up_share) AS x_from,
    max(late_spend_up_share) AS x_to,
    regr_intercept(march_index, late_spend_up_share)
    + regr_slope(march_index, late_spend_up_share) * min(late_spend_up_share) AS y_from,
    regr_intercept(march_index, late_spend_up_share)
    + regr_slope(march_index, late_spend_up_share) * max(late_spend_up_share) AS y_to,
    'Across the ' || count(*) || ' department-years shown, the correlation is r = '
    || format('{:.2f}', corr(late_spend_up_share, march_index)) || ' (the dashed line).' AS sentence
FROM ${linking}
HAVING count(*) >= 3
```

```sql selected_points
SELECT late_spend_up_share, march_index, selected_label
FROM ${linking}
WHERE selected_label IS NOT NULL
```

```sql other_selected_years
SELECT late_spend_up_share, march_index
FROM ${linking}
WHERE is_selected_department
    AND selected_label IS NULL
```

<ScatterPlot
    data={linking}
    x=late_spend_up_share
    y=march_index
    series=position
    seriesColors={{"Expected underspend above the limit": "nonpay", "At or below the limit": "pay", "No comparison": "context"}}
    xFmt="0%"
    yFmt="0.00"
    xAxisTitle="Late spend-up after December (K18)"
    yAxisTitle="March index (K03)"
    pointSize=9
    chartAreaHeight=320
    title="Late spend-up vs the March index, named departments, {inputs.budget.value}"
    subtitle="Accruals · one dot per department-year · controllable spend · source: OSCAR"
    emptySet=pass
    emptyMessage="No department-years with both measures."
>
    <ReferenceLine y=1 label="1.0 = run rate" hideValue=true color=base-content-muted />
    {#if fit.length > 0}
    <ReferenceLine data={fit} x=x_from y=y_from x2=x_to y2=y_to hideValue=true color=base-content />
    {/if}
    {#if other_selected_years.length > 0}
    <ReferencePoint data={other_selected_years} x=late_spend_up_share y=march_index color=base-content symbolSize=6 />
    {/if}
    {#if selected_points.length > 0}
    <ReferencePoint data={selected_points} x=late_spend_up_share y=march_index label=selected_label color=base-content labelPosition=right />
    {/if}
</ScatterPlot>

A dot to the right means the department spent more after December than it forecast then; a dot high up means its March was well above its April–February average. The two are partly linked by construction (a March above forecast raises both), so the line shows association, not cause. Colour shows the carry-forward position at December, on RDEL in 2016-17 to 2021-22; later years and CDEL have no comparison. The selected department's years are the small dark points, and the selected year is labelled. <Value data={fit} column=sentence emptySet=pass emptyMessage="" />

<DataTable data={linking} rows=10 emptySet=pass emptyMessage="No department-years with both measures.">
    <Column id=department title="Department" />
    <Column id=fy title="FY" />
    <Column id=late_spend_up_share title="K18 late spend-up" fmt="0%" />
    <Column id=march_index title="K03 March index" fmt="0.00" />
    <Column id=position title="Carry-forward position" />
</DataTable>

```sql wording_rule
SELECT
    variant,
    CASE variant WHEN 'headline' THEN '2016-17 to 2019-20' ELSE '2016-17 to 2021-22, with the COVID years' END AS years,
    above_count,
    at_or_below_count,
    above_excess,
    below_excess,
    excess_gap,
    wording
FROM yearend.wording_rule
ORDER BY variant = 'headline' DESC
```

```sql wording_answer
SELECT
    'Departments that expected, at December, to underspend by more than they could carry forward ('
    || above_count::INTEGER || ' department-years) had a smaller first-reported non-pay March excess than the rest ('
    || at_or_below_count::INTEGER || '): ' || format('{:.2f}', above_excess) || ' against ' || format('{:.2f}', below_excess)
    || ' index points. So any non-pay-specific March excess is described as "' || wording || '".' AS sentence
FROM ${wording_rule}
WHERE variant = 'headline'
    AND above_excess < below_excess
UNION ALL
SELECT
    'Departments that expected, at December, to underspend by more than they could carry forward had a first-reported non-pay March excess '
    || format('{:.2f}', excess_gap) || ' index points higher than the rest. The rule''s result: ' || wording || '.' AS sentence
FROM ${wording_rule}
WHERE variant = 'headline'
    AND above_excess >= below_excess
```

### The wording rule

<Value data={wording_answer} column=sentence emptySet=pass emptyMessage="The wording rule hasn't been run on this release." />

The rule was set before the result (ADR 0006): the March excess could be called behaviour only if department-years above the limit showed an excess at least 0.10 higher than the rest, with at least 8 on each side. It was run once (ADR 0025). The excess is non-pay minus pay, March over the April–February run rate, March as first reported.

<DataTable data={wording_rule} emptySet=pass emptyMessage="The wording rule hasn't been run on this release.">
    <Column id=years title="Years" />
    <Column id=above_count title="Above the limit (n)" />
    <Column id=at_or_below_count title="At or below (n)" />
    <Column id=above_excess title="Excess above" fmt="0.000" />
    <Column id=below_excess title="Excess at or below" fmt="0.000" />
    <Column id=excess_gap title="Gap" fmt="0.000" />
    <Column id=wording title="Wording" />
</DataTable>

The definitions are in docs/design/03-kpi-definitions.md.

Data release: <Value data={release} column=tag />

```sql release
SELECT tag FROM yearend.release
```
