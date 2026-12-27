-- The spike test, the stage 1 decision gate (doc 03 Q1b; ADR 0006 section 4, amended by ADR 0012),
-- per test variant and named department pooled over the department's gate years, plus one 'all' row
-- per variant that pools the valid departments and holds the outcome (K36). Pooled indices are
-- ratios of summed numerators and denominators, never averages of ratios, and the mart keeps both
-- (ADR 0004). The thresholds are fixed by ADR 0006 and don't change after results.
{% set month_columns = ['apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec', 'jan', 'feb', 'mar'] %}

WITH department_months AS (
    SELECT
        department_year.variant,
        department_year.group_code,
        department_year.fy,
        department_year.is_in_gate,
        calendar_month.fiscal_month,
        CASE calendar_month.fiscal_month
            {% for month in month_columns %}
                WHEN {{ loop.index }} THEN department_year.pay_{{ month }}_gbp
            {% endfor %}
        END AS pay_gbp,
        CASE calendar_month.fiscal_month
            {% for month in month_columns %}
                WHEN {{ loop.index }} THEN department_year.non_pay_{{ month }}_gbp
            {% endfor %}
        END AS non_pay_gbp
    FROM {{ ref('int_spike_test_department_year') }} AS department_year
    CROSS JOIN RANGE(1, 13) AS calendar_month (fiscal_month)
),

months AS (
    SELECT
        variant,
        group_code,
        fy,
        fiscal_month,
        is_in_gate,
        pay_gbp,
        non_pay_gbp,
        -- Month m's baseline is the mean of the other ten months among April to February, and March's
        -- is all eleven, so March is in no baseline
        (
            SUM(pay_gbp) FILTER (WHERE fiscal_month <= 11) OVER department_year
            - CASE WHEN fiscal_month <= 11 THEN pay_gbp ELSE 0 END
        ) / CASE WHEN fiscal_month <= 11 THEN 10 ELSE 11 END AS pay_baseline_gbp,
        (
            SUM(non_pay_gbp) FILTER (WHERE fiscal_month <= 11) OVER department_year
            - CASE WHEN fiscal_month <= 11 THEN non_pay_gbp ELSE 0 END
        ) / CASE WHEN fiscal_month <= 11 THEN 10 ELSE 11 END AS non_pay_baseline_gbp
    FROM department_months
    WINDOW department_year AS (PARTITION BY variant, group_code, fy)
),

departments AS (
    SELECT
        variant,
        group_code,
        COUNT(DISTINCT fy) FILTER (WHERE is_in_gate) AS gate_year_count,
        STRING_AGG(DISTINCT fy, ', ' ORDER BY fy) FILTER (WHERE is_in_gate) AS gate_years,
        -- A department has a valid result with at least 3 gate years
        COUNT(DISTINCT fy) FILTER (WHERE is_in_gate) >= 3 AS is_valid
    FROM months
    GROUP BY
        variant,
        group_code
),

pooled AS (
    SELECT
        variant,
        group_code,
        fiscal_month,
        SUM(pay_gbp) FILTER (WHERE is_in_gate) AS pay_gbp,
        SUM(pay_baseline_gbp) FILTER (WHERE is_in_gate) AS pay_baseline_gbp,
        SUM(non_pay_gbp) FILTER (WHERE is_in_gate) AS non_pay_gbp,
        SUM(non_pay_baseline_gbp) FILTER (WHERE is_in_gate) AS non_pay_baseline_gbp
    FROM months
    GROUP BY
        variant,
        group_code,
        fiscal_month

    UNION ALL

    -- The same pooling over every valid department's gate years gives X0_all
    SELECT
        months.variant,
        'all' AS group_code,
        months.fiscal_month,
        SUM(months.pay_gbp) FILTER (WHERE months.is_in_gate AND departments.is_valid) AS pay_gbp,
        SUM(months.pay_baseline_gbp) FILTER (WHERE months.is_in_gate AND departments.is_valid)
            AS pay_baseline_gbp,
        SUM(months.non_pay_gbp) FILTER (WHERE months.is_in_gate AND departments.is_valid) AS non_pay_gbp,
        SUM(months.non_pay_baseline_gbp) FILTER (WHERE months.is_in_gate AND departments.is_valid)
            AS non_pay_baseline_gbp
    FROM months
    INNER JOIN departments
        ON months.variant = departments.variant
        AND months.group_code = departments.group_code
    GROUP BY
        months.variant,
        months.fiscal_month
),

-- X_m = NP_m - P_m for each month; March's is X0
excesses AS (
    SELECT
        variant,
        group_code,
        fiscal_month,
        pay_gbp,
        pay_baseline_gbp,
        non_pay_gbp,
        non_pay_baseline_gbp,
        non_pay_gbp / NULLIF(non_pay_baseline_gbp, 0) - pay_gbp / NULLIF(pay_baseline_gbp, 0) AS excess
    FROM pooled
),

ranked AS (
    SELECT
        variant,
        group_code,
        fiscal_month,
        pay_gbp,
        pay_baseline_gbp,
        non_pay_gbp,
        non_pay_baseline_gbp,
        excess,
        MAX(excess) FILTER (WHERE fiscal_month = 12) OVER (PARTITION BY variant, group_code) AS march_excess
    FROM excesses
),

by_department AS (
    SELECT
        variant,
        group_code,
        {% for month in month_columns %}
            MAX(pay_gbp) FILTER (WHERE fiscal_month = {{ loop.index }}) AS pay_{{ month }}_gbp,
            MAX(pay_baseline_gbp) FILTER (WHERE fiscal_month = {{ loop.index }})
                AS pay_{{ month }}_baseline_gbp,
            MAX(non_pay_gbp) FILTER (WHERE fiscal_month = {{ loop.index }}) AS non_pay_{{ month }}_gbp,
            MAX(non_pay_baseline_gbp) FILTER (WHERE fiscal_month = {{ loop.index }})
                AS non_pay_{{ month }}_baseline_gbp,
            MAX(excess) FILTER (WHERE fiscal_month = {{ loop.index }}) AS excess_{{ month }},
        {% endfor %}
        -- K34: how many of the 11 placebo excesses the March excess beats; a tie doesn't beat
        COUNT(*) FILTER (WHERE fiscal_month <= 11 AND march_excess > excess) AS placebo_rank
    FROM ranked
    GROUP BY
        variant,
        group_code
),

passes AS (
    SELECT
        by_department.variant,
        by_department.group_code,
        departments.gate_year_count,
        departments.is_valid,
        -- Pass: X0 > 0 and K34 >= 10, the 90th percentile rule made exact for 11 values
        (
            departments.is_valid
            AND by_department.excess_mar > 0
            AND by_department.placebo_rank >= 10
        ) AS is_pass
    FROM by_department
    INNER JOIN departments
        ON by_department.variant = departments.variant
        AND by_department.group_code = departments.group_code
),

-- K36, evaluated in order: the first match wins
outcomes AS (
    SELECT
        overall.variant,
        SUM(passes.gate_year_count) FILTER (WHERE passes.is_valid) AS gate_year_count,
        COUNT(*) FILTER (WHERE passes.is_valid) AS valid_department_count,
        COUNT(*) FILTER (WHERE passes.is_pass) AS passing_department_count,
        CASE
            WHEN overall.excess_mar < 0.05 THEN 'Bookkeeping'
            WHEN COUNT(*) FILTER (WHERE passes.is_valid) >= 8
                AND COUNT(*) FILTER (WHERE passes.is_pass) >= 6
                THEN 'Non-pay-specific March excess'
            ELSE 'Mixed'
        END AS spike_test_outcome
    FROM by_department AS overall
    INNER JOIN passes
        ON overall.variant = passes.variant
    WHERE overall.group_code = 'all'
    GROUP BY
        overall.variant,
        overall.excess_mar
)

SELECT
    by_department.variant,
    by_department.group_code,
    COALESCE(departments.gate_year_count, outcomes.gate_year_count) AS gate_year_count,
    departments.gate_years,
    departments.is_valid,
    {% for month in month_columns %}
        by_department.pay_{{ month }}_gbp,
        by_department.pay_{{ month }}_baseline_gbp,
        by_department.non_pay_{{ month }}_gbp,
        by_department.non_pay_{{ month }}_baseline_gbp,
        by_department.excess_{{ month }},
    {% endfor %}
    -- NP0 and P0; excess_mar is X0, or X0_all on the 'all' row
    by_department.non_pay_mar_gbp / NULLIF(by_department.non_pay_mar_baseline_gbp, 0) AS non_pay_march_index,
    by_department.pay_mar_gbp / NULLIF(by_department.pay_mar_baseline_gbp, 0) AS pay_march_index,
    CASE WHEN by_department.group_code <> 'all' THEN by_department.placebo_rank END AS placebo_rank,
    passes.is_pass,
    outcomes.valid_department_count,
    outcomes.passing_department_count,
    outcomes.spike_test_outcome,
    -- Fewer than 8 valid departments is reported as insufficient data, within Mixed
    outcomes.spike_test_outcome = 'Mixed' AND outcomes.valid_department_count < 8 AS is_insufficient_data
FROM by_department
LEFT JOIN departments
    ON by_department.variant = departments.variant
    AND by_department.group_code = departments.group_code
LEFT JOIN passes
    ON by_department.variant = passes.variant
    AND by_department.group_code = passes.group_code
LEFT JOIN outcomes
    ON by_department.variant = outcomes.variant
    AND by_department.group_code = 'all'
