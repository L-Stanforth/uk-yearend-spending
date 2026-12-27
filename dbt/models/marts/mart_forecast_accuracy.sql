-- Forecast accuracy (doc 03 Q3) per departmental group, control budget, FY and forecast return
-- (R0 to R12). K14 is the return's controllable spend over months 1 to 12, null under the
-- missing-return rule (ADR 0005 rule 3) and the implausible-return rule (ADR 0022). K15 compares it
-- with A, the final return's (R13) months 1 to 12 (ADR 0003 C3), only where A is at least £100m,
-- so small bodies' ratios don't swamp the means (ADR 0024). K17 is the plan (K09) less the
-- return's forecast on the control-total definition, at the budget group (FCO joins FCDO), in plan
-- years with a plan that passed its benchmark (ADR 0023).
WITH forecast_rows AS (
    SELECT
        resolved.group_code,
        resolved.fy,
        resolved.return_no,
        resolved.control_budget,
        NOT flags.is_non_cash AND NOT flags.is_provision_utilisation AS is_controllable,
        -- Control totals as published: resource or capital rows outside the depreciation ringfence
        resolved.economic_budget_code IN ('RESOURCE', 'CAPITAL')
        AND resolved.economic_ringfence_code IS DISTINCT FROM 'RINGFENCED' AS is_control_total,
        resolved.amount_gbp
    FROM {{ ref('int_oscar_status_resolved') }} AS resolved
    INNER JOIN {{ ref('account_flags') }} AS flags
        ON resolved.account_code = flags.account_code
    WHERE resolved.version_kind = 'return'
        AND resolved.control_budget IN ('RDEL', 'CDEL')
        AND resolved.fiscal_month BETWEEN 1 AND 12
),

totals AS (
    SELECT
        group_code,
        fy,
        return_no,
        control_budget,
        SUM(amount_gbp) FILTER (WHERE is_controllable) AS controllable_gbp,
        SUM(amount_gbp) FILTER (WHERE is_control_total) AS control_total_gbp
    FROM forecast_rows
    GROUP BY
        group_code,
        fy,
        return_no,
        control_budget
),

-- Every slice a group reported in any return that year; a return with no rows for it counts as zero
slices AS (
    SELECT DISTINCT
        group_code,
        fy,
        control_budget
    FROM totals
),

returns AS (
    SELECT
        slices.group_code,
        slices.fy,
        slices.control_budget,
        group_return.return_no,
        calendar.return_label,
        calendar.months_outturn,
        12 - calendar.months_outturn AS horizon_months,
        calendar.is_r_se,
        group_return.is_null_return,
        COALESCE(implausible.is_implausible, FALSE) AS is_implausible,
        group_return.is_arrears,
        -- is_missing reaches R13, which the null rule (R0 to R12) doesn't cover
        group_return.is_null_return OR group_return.is_missing OR COALESCE(implausible.is_implausible, FALSE)
            AS is_forecast_null,
        COALESCE(totals.controllable_gbp, 0) AS controllable_gbp,
        COALESCE(totals.control_total_gbp, 0) AS control_total_gbp
    FROM slices
    INNER JOIN {{ ref('int_oscar_return_dept') }} AS group_return
        ON slices.group_code = group_return.group_code
        AND slices.fy = group_return.fy
    INNER JOIN {{ ref('release_calendar') }} AS calendar
        ON group_return.fy = calendar.fy
        AND group_return.return_no = calendar.return_no
    LEFT JOIN {{ ref('int_oscar_return_implausible') }} AS implausible
        ON slices.group_code = implausible.group_code
        AND slices.fy = implausible.fy
        AND group_return.return_no = implausible.return_no
        AND slices.control_budget = implausible.control_budget
    LEFT JOIN totals
        ON slices.group_code = totals.group_code
        AND slices.fy = totals.fy
        AND group_return.return_no = totals.return_no
        AND slices.control_budget = totals.control_budget
),

-- A: the final return's months 1 to 12; null when the group didn't file it
actuals AS (
    SELECT
        group_code,
        fy,
        control_budget,
        controllable_gbp AS actual_gbp
    FROM returns
    WHERE return_no = 13
        AND NOT is_forecast_null
),

-- K17 at the budget group. A member group that filed no forecast that year (FCO after the merger)
-- is left out; one that filed but has a null return makes the budget group's forecast null.
budget_forecasts AS (
    SELECT
        COALESCE(group_map.budget_group_code, returns.group_code) AS budget_group_code,
        returns.fy,
        returns.return_no,
        returns.control_budget,
        CASE WHEN NOT BOOL_OR(returns.is_forecast_null) THEN SUM(returns.control_total_gbp) END
            AS control_total_forecast_gbp
    FROM returns
    LEFT JOIN {{ ref('budget_group_map') }} AS group_map
        ON returns.fy = group_map.fy
        AND returns.group_code = group_map.group_code
    WHERE returns.return_no <= 12
        AND EXISTS (
            SELECT 1
            FROM returns AS filed
            WHERE filed.group_code = returns.group_code
                AND filed.fy = returns.fy
                AND filed.control_budget = returns.control_budget
                AND filed.return_no <= 12
                AND NOT filed.is_forecast_null
        )
    GROUP BY
        COALESCE(group_map.budget_group_code, returns.group_code),
        returns.fy,
        returns.return_no,
        returns.control_budget
),

measured AS (
    SELECT
        returns.group_code,
        returns.fy,
        returns.control_budget,
        returns.return_no,
        returns.return_label,
        returns.months_outturn,
        returns.horizon_months,
        returns.is_r_se,
        returns.is_null_return,
        returns.is_implausible,
        returns.is_arrears,
        CASE WHEN NOT returns.is_forecast_null THEN returns.controllable_gbp END AS forecast_gbp,
        actuals.actual_gbp,
        NOT returns.is_forecast_null AND actuals.actual_gbp >= 100000000 AS is_error_measured,
        budget.plan_gbp,
        budget_forecasts.control_total_forecast_gbp
    FROM returns
    LEFT JOIN actuals
        ON returns.group_code = actuals.group_code
        AND returns.fy = actuals.fy
        AND returns.control_budget = actuals.control_budget
    LEFT JOIN {{ ref('mart_budget_outturn') }} AS budget
        ON returns.group_code = budget.group_code
        AND returns.fy = budget.fy
        AND returns.control_budget = budget.control_budget
        AND budget.plan_check <> 'outside'
    LEFT JOIN budget_forecasts
        ON returns.group_code = budget_forecasts.budget_group_code
        AND returns.fy = budget_forecasts.fy
        AND returns.return_no = budget_forecasts.return_no
        AND returns.control_budget = budget_forecasts.control_budget
    WHERE returns.return_no <= 12
)

SELECT
    measured.group_code,
    measured.fy,
    measured.control_budget,
    measured.return_no,
    measured.return_label,
    measured.months_outturn,
    measured.horizon_months,
    measured.is_r_se,
    included.is_included,
    included.is_named_10,
    {{ is_covid_regime('measured.fy') }} AS is_covid_regime,
    measured.is_null_return,
    measured.is_implausible,
    measured.is_arrears,
    measured.forecast_gbp,
    measured.actual_gbp,
    measured.forecast_gbp - measured.actual_gbp AS error_gbp,
    COALESCE(measured.is_error_measured, FALSE) AS is_error_measured,
    CASE
        WHEN measured.is_error_measured
            THEN (measured.forecast_gbp - measured.actual_gbp) / measured.actual_gbp
    END AS error_share,
    CASE
        WHEN measured.is_error_measured
            THEN ABS(measured.forecast_gbp - measured.actual_gbp) / measured.actual_gbp
    END AS abs_error_share,
    measured.plan_gbp,
    CASE WHEN measured.plan_gbp IS NOT NULL THEN measured.control_total_forecast_gbp END
        AS control_total_forecast_gbp,
    measured.plan_gbp - measured.control_total_forecast_gbp AS forecast_underspend_gbp
FROM measured
LEFT JOIN {{ ref('included_groups') }} AS included
    ON measured.group_code = included.group_code
    AND measured.fy = included.fy
