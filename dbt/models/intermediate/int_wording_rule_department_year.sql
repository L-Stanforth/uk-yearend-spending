-- The K36 wording rule's inputs (ADR 0006 section 4), per named department and plan year: the
-- department's expected RDEL underspend at the December return (K17 at r_SE) against its
-- carry-forward limit (K12), and its first-reported March and run rate on the pay and non-pay
-- RDEL slices from the spike test's headline variant. A department-year is split only where both
-- K17 and K12 exist, so a plan that missed its benchmark (ADR 0023) or a null December return
-- (ADR 0022, ADR 0024) leaves it out.
WITH spike AS (
    SELECT
        group_code,
        fy,
        is_in_gate,
        gate_exclusion_reason,
        pay_march_index,
        non_pay_march_index,
        pay_mar_gbp,
        pay_run_rate_gbp,
        non_pay_mar_gbp,
        non_pay_run_rate_gbp
    FROM {{ ref('int_spike_test_department_year') }}
    WHERE variant = 'headline'
),

positions AS (
    SELECT
        budget.group_code,
        budget.fy,
        forecast.forecast_underspend_gbp AS forecast_underspend_at_r_se_gbp,
        budget.carry_forward_limit_gbp
    FROM {{ ref('mart_budget_outturn') }} AS budget
    LEFT JOIN {{ ref('mart_forecast_accuracy') }} AS forecast
        ON budget.group_code = forecast.group_code
        AND budget.fy = forecast.fy
        AND budget.control_budget = forecast.control_budget
        AND forecast.is_r_se
    WHERE budget.control_budget = 'RDEL'
        AND budget.is_named_10
),

arrears AS (
    SELECT
        group_code,
        fy,
        BOOL_OR(is_arrears) AS is_arrears
    FROM {{ ref('int_oscar_return_dept') }}
    GROUP BY
        group_code,
        fy
)

SELECT
    positions.group_code,
    positions.fy,
    positions.fy IN ('2020-21', '2021-22') AS is_covid_regime,
    positions.forecast_underspend_at_r_se_gbp,
    positions.carry_forward_limit_gbp,
    positions.forecast_underspend_at_r_se_gbp > positions.carry_forward_limit_gbp AS is_above_limit,
    COALESCE(spike.is_in_gate, FALSE) AS is_in_gate,
    spike.gate_exclusion_reason,
    -- The gate stops at 'COVID regime', so the COVID sensitivity checks these itself
    COALESCE(arrears.is_arrears, FALSE) AS is_arrears,
    spike.pay_march_index,
    spike.non_pay_march_index,
    spike.pay_mar_gbp,
    spike.pay_run_rate_gbp,
    spike.non_pay_mar_gbp,
    spike.non_pay_run_rate_gbp
FROM positions
LEFT JOIN spike
    ON positions.group_code = spike.group_code
    AND positions.fy = spike.fy
LEFT JOIN arrears
    ON positions.group_code = arrears.group_code
    AND positions.fy = arrears.fy
