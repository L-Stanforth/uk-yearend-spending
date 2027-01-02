---
title: Budget vs actual
hide_toc: true
---

```sql fy_options
SELECT DISTINCT fy
FROM yearend.budget_outturn
ORDER BY fy DESC
```

```sql department_options
SELECT
    budget.group_code,
    arg_max(departments.department, budget.fy) AS department,
    bool_or(budget.is_named_10) AS is_named_10
FROM yearend.budget_outturn AS budget
JOIN yearend.departments AS departments
    ON budget.group_code = departments.group_code
    AND budget.fy = departments.fy
GROUP BY budget.group_code
```

<Dropdown data={fy_options} name=fy value=fy title="Financial year" order="fy desc" defaultValue={fy_options[0]?.fy} /> <Dropdown data={department_options} name=department value=group_code label=department title="Department" order="is_named_10 desc, department" defaultValue="DFT004" /> <Dropdown name=budget title="Control total"><DropdownOption value=RDEL /><DropdownOption value=CDEL /></Dropdown>

HM Treasury hasn't published Plans since 2021-22, so this page covers 2016-17 to 2021-22. 2020-21 and 2021-22 are the COVID regime.

```sql named_10
SELECT
    departments.department,
    budget.group_code,
    budget.fy,
    budget.plan_check,
    budget.plan_m,
    budget.outturn_m,
    budget.underspend_m,
    budget.underspend_share,
    budget.carry_forward_limit_m,
    budget.carry_forward_taken_m,
    budget.carry_forward_in_m,
    budget.underspend_before_carry_forward_m,
    budget.limit_used_share,
    CASE budget.plan_check
        WHEN 'within' THEN 'Within'
        WHEN 'outside' THEN 'Outside: K11 to K13 n/a'
        ELSE 'Not checked'
    END AS plan_check_label
FROM yearend.budget_outturn AS budget
JOIN yearend.departments AS departments
    ON budget.group_code = departments.group_code
    AND budget.fy = departments.fy
WHERE budget.is_named_10
    AND budget.fy = '${inputs.fy.value}'
    AND budget.control_budget = '${inputs.budget.value}'
```

```sql answer
SELECT
    'In ' || pooled.fy || ', the named departments underspent £' || format('{:,.2f}', pooled.underspend_m / 1e3)
    || 'bn (' || format('{:.1f}', 100 * pooled.underspend_share) || '%) against final ' || pooled.control_budget
    || ' plans of £' || format('{:,.1f}', pooled.plan_m / 1e3) || 'bn, after carry-forward.'
    || coalesce(
        ' Left out because the plan missed its Supplementary Estimates benchmark: '
        || (SELECT string_agg(department, ', ') FROM ${named_10} WHERE plan_check = 'outside') || '.',
        ''
    ) AS sentence
FROM yearend.budget_pooled AS pooled
WHERE pooled.fy = '${inputs.fy.value}'
    AND pooled.control_budget = '${inputs.budget.value}'
    AND pooled.departments > 0
```

<Value data={answer} column=sentence emptySet=pass emptyMessage="No budget data for this year and control total." />

## Where the underspend came from

```sql bridge_steps
SELECT
    department AS label,
    underspend_m AS step_m,
    CASE WHEN underspend_m >= 0 THEN 'Underspend' ELSE 'Overspend' END AS kind
FROM ${named_10}
WHERE underspend_share IS NOT NULL
```

```sql bridge
-- A contribution waterfall: each department's underspend stacks onto the ones before it, then the total.
-- base_m is the bar's lower edge and height_m its length, so the chart only draws what's computed here.
WITH ordered AS (
    SELECT
        label,
        step_m,
        kind,
        row_number() OVER (ORDER BY step_m DESC) AS step_order
    FROM ${bridge_steps}
),

running AS (
    SELECT
        label,
        step_m,
        kind,
        step_order,
        coalesce(sum(step_m) OVER (ORDER BY step_order ROWS BETWEEN UNBOUNDED PRECEDING AND 1 PRECEDING), 0)
            AS before_m
    FROM ordered
)

SELECT
    label,
    step_order,
    kind,
    step_m,
    least(before_m, before_m + step_m) AS base_m,
    abs(step_m) AS height_m
FROM running
UNION ALL
SELECT
    'Named departments' AS label,
    count(*) + 1 AS step_order,
    'Total' AS kind,
    sum(step_m) AS step_m,
    least(0, sum(step_m)) AS base_m,
    abs(sum(step_m)) AS height_m
FROM ${bridge_steps}
HAVING count(*) > 0
ORDER BY step_order
```

{#if bridge.length > 0}

<ECharts
    data={bridge}
    height="420px"
    config={{
        title: {
            text: `Underspend by department, ${inputs.budget.value}, ${inputs.fy.value} (K11)`,
            subtext: 'Accruals · £m · final plan less outturn, after carry-forward · source: OSCAR',
            textStyle: { fontSize: 14 },
            subtextStyle: { fontSize: 12 }
        },
        // left: ECharts measures labels before the Inter font loads, so at 10 the longest is cut off
        grid: { top: 70, left: 25, right: 30, bottom: 30, containLabel: true },
        tooltip: {
            trigger: 'item',
            formatter: (point) => point.seriesIndex === 1
                ? `${bridge[point.dataIndex].label}<br/>${bridge[point.dataIndex].kind}: £${Math.round(bridge[point.dataIndex].step_m).toLocaleString('en-GB')}m`
                : ''
        },
        yAxis: {
            type: 'category',
            inverse: true,
            data: bridge.map((row) => row.label),
            axisTick: { show: false },
            axisLabel: { interval: 0, fontSize: 11 }
        },
        xAxis: {
            type: 'value',
            name: '£m',
            nameLocation: 'middle',
            nameGap: 25,
            min: (extent) => Math.min(0, extent.min),
            axisLabel: { formatter: (value) => value.toLocaleString('en-GB') }
        },
        series: [
            {
                type: 'bar',
                stack: 'bridge',
                stackStrategy: 'all',
                silent: true,
                itemStyle: { color: 'transparent' },
                data: bridge.map((row) => row.base_m)
            },
            {
                type: 'bar',
                stack: 'bridge',
                stackStrategy: 'all',
                barCategoryGap: '30%',
                itemStyle: { borderRadius: 2 },
                data: bridge.map((row) => ({
                    value: row.height_m,
                    itemStyle: { color: row.kind === 'Underspend' ? '#257de0' : row.kind === 'Overspend' ? '#f47230' : '#9c9c9c' }
                }))
            }
        ]
    }}
/>

{/if}

Blue is an underspend, orange an overspend and grey the total. Each bar starts where the one before it ended, so the total is the sum of the department bars. A department whose plan missed its benchmark is left out, as its underspend is n/a.

<DataTable data={bridge} rows=12 emptySet=pass emptyMessage="No underspend to show for this year and control total.">
    <Column id=label title="Department" />
    <Column id=kind title="Kind" />
    <Column id=step_m title="Underspend £m" fmt="#,##0" />
</DataTable>

## Carry-forward against the limit

```sql limit_use
SELECT
    department,
    limit_used_share,
    CASE WHEN group_code = '${inputs.department.value}' THEN 'Selected' ELSE 'Other named departments' END AS emphasis
FROM ${named_10}
WHERE limit_used_share IS NOT NULL
ORDER BY limit_used_share DESC
```

<!-- leftPadding: ECharts measures labels before the Inter font loads, so without it the longest loses a letter -->
<BarChart
    data={limit_use}
    x=department
    y=limit_used_share
    series=emphasis
    swapXY=true
    leftPadding=25
    sort=false
    seriesColors={{"Selected": "selected", "Other named departments": "context"}}
    yFmt="0%"
    yAxisTitle="Share of limit used"
    title="Net carry-forward as a share of the limit (K13), {inputs.budget.value}, {inputs.fy.value}"
    subtitle="Budget Exchange · share · carry-forward taken less carry-forward brought in, over the limit · source: OSCAR"
    emptySet=pass
    emptyMessage="No carry-forward limit for this year and control total."
>
    <ReferenceLine y=1 label="Limit" hideValue=true labelPosition=belowEnd color=base-content-muted />
</BarChart>

The line at 100% is the carry-forward limit (K12): the Budget Exchange rate times the final plan. A bar past it means the department took more than the limit, net of carry-forward it brought in from the year before; HM Treasury can agree more case by case. A negative bar means it brought in more than it took.

## Underspend by year

```sql selected_series
SELECT department
FROM ${department_options}
WHERE group_code = '${inputs.department.value}'
```

```sql underspend_trend
SELECT
    budget.fy,
    selected.department AS series,
    budget.underspend_share
FROM yearend.budget_outturn AS budget
CROSS JOIN ${selected_series} AS selected
WHERE budget.group_code = '${inputs.department.value}'
    AND budget.control_budget = '${inputs.budget.value}'
UNION ALL
SELECT
    fy,
    'Named departments' AS series,
    underspend_share
FROM yearend.budget_pooled
WHERE control_budget = '${inputs.budget.value}'
ORDER BY fy
```

<LineChart
    data={underspend_trend}
    x=fy
    y=underspend_share
    series=series
    sort=false
    seriesColors={{[selected_series[0]?.department]: "selected", "Named departments": "context"}}
    yFmt="0.0%"
    yAxisTitle="Underspend % of plan"
    markers=true
    title="Underspend as a share of the final plan (K11 %), {inputs.budget.value}"
    subtitle="Accruals · % of final plan · after carry-forward · source: OSCAR"
    emptySet=pass
    emptyMessage="No underspend for this department."
>
    <ReferenceLine y=0 color=base-content-muted />
    <ReferenceArea xMin="2020-21" xMax="2021-22" label="COVID regime" color=base-content-muted opacity=0.3 />
</LineChart>

```sql underspend_by_year
SELECT
    fy,
    max(underspend_share) FILTER (WHERE series <> 'Named departments') AS selected_share,
    max(underspend_share) FILTER (WHERE series = 'Named departments') AS named_share
FROM ${underspend_trend}
GROUP BY fy
ORDER BY fy
```

<DataTable data={underspend_by_year} rows=10 emptySet=pass emptyMessage="No underspend for this department.">
    <Column id=fy title="FY" />
    <Column id=selected_share title="Selected department K11 %" fmt="0.0%" />
    <Column id=named_share title="Named departments K11 %" fmt="0.0%" />
</DataTable>

The grey line pools the named departments (total underspend over total plan) where each department's underspend is defined. A gap in the selected line, or a blank in the table, is a year whose plan missed its benchmark.

## Budget table

<DataTable data={named_10} rows=10 emptySet=pass emptyMessage="No budget data for this year and control total.">
    <Column id=department title="Department" />
    <Column id=plan_m title="K09 final plan £m" fmt="#,##0" />
    <Column id=outturn_m title="K10 outturn £m" fmt="#,##0" />
    <Column id=underspend_m title="K11 underspend £m" fmt="#,##0" />
    <Column id=underspend_share title="K11 %" fmt="0.0%" />
    <Column id=carry_forward_limit_m title="K12 limit £m" fmt="#,##0" />
    <Column id=carry_forward_taken_m title="Carry-forward taken £m" fmt="#,##0" />
    <Column id=carry_forward_in_m title="Brought in £m" fmt="#,##0" />
    <Column id=underspend_before_carry_forward_m title="Underspend before carry-forward £m" fmt="#,##0" />
    <Column id=limit_used_share title="K13 share of limit" fmt="0%" />
    <Column id=plan_check_label title="Plan vs Supplementary Estimates" />
</DataTable>

The final plan is the plan as at the year's Supplementary Estimates, checked against the published Estimates limits (±1% or £50m). The definitions are in docs/design/03-kpi-definitions.md and the benchmark in ADR 0023.

Data release: <Value data={release} column=tag />

```sql release
SELECT tag FROM yearend.release
```
