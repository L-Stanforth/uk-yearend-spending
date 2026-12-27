-- Controllable spend (doc 03 spend definitions) by month, from the final return (K01) and the
-- first return with March as an actual (K03b, K06). The release calendar picks both returns.
-- R13 Period 0 stays fiscal month 0 and is never added to March (ADR 0006 rule 3.4). A group's
-- return that the null rule nulls (int_oscar_return_dept) contributes nothing, so its months are
-- null, not zero; so does an R12 in arrears (ADR 0006 rule 3.2). Utilisation of provisions stays out
-- of controllable spend (ADR 0009) but is kept apart, with bought-in staff (ESA-P2) and the DEL
-- income rows coded neither resource nor capital (ADR 0015), for the spike test's sensitivities.
WITH controllable AS (
    SELECT
        resolved.group_code,
        resolved.fy,
        resolved.fiscal_month,
        resolved.control_budget,
        CASE
            WHEN flags.is_pay THEN 'pay'
            ELSE 'non-pay'
        END AS cost_type,
        calendar.is_final,
        calendar.is_first_march_actual,
        flags.is_provision_utilisation,
        flags.esa_group_code = 'ESA-P2' AS is_esa_p2,
        (
            resolved.control_budget = 'RDEL'
            AND resolved.economic_budget_code IS DISTINCT FROM 'RESOURCE'
        ) AS is_unclassified_income,
        resolved.amount_gbp
    FROM {{ ref('int_oscar_status_resolved') }} AS resolved
    INNER JOIN {{ ref('release_calendar') }} AS calendar
        ON resolved.fy = calendar.fy
        AND resolved.return_no = calendar.return_no
    INNER JOIN {{ ref('account_flags') }} AS flags
        ON resolved.account_code = flags.account_code
    INNER JOIN {{ ref('int_oscar_return_dept') }} AS group_return
        ON resolved.group_code = group_return.group_code
        AND resolved.fy = group_return.fy
        AND resolved.return_no = group_return.return_no
    WHERE resolved.control_budget IN ('RDEL', 'CDEL')
        AND NOT group_return.is_null_return
        AND NOT group_return.is_arrears
        AND NOT flags.is_non_cash
        AND (
            calendar.is_final
            OR (calendar.is_first_march_actual AND resolved.fiscal_month BETWEEN 1 AND 12)
        )
),

-- OSCAR I publishes no zero rows, and the in-year files few. A slice with no rows in a month the
-- group reported is zero; a month the group didn't report at all is missing, so it stays null
-- (doc 03 K02).
reported_months AS (
    SELECT
        group_code,
        fy,
        fiscal_month,
        BOOL_OR(is_final) AS is_in_final,
        BOOL_OR(is_first_march_actual) AS is_in_first_reported
    FROM controllable
    WHERE NOT is_provision_utilisation
    GROUP BY
        group_code,
        fy,
        fiscal_month
),

slices AS (
    SELECT DISTINCT
        controllable.group_code,
        controllable.fy,
        controllable.control_budget,
        cost_types.cost_type
    FROM controllable
    CROSS JOIN (VALUES ('pay'), ('non-pay')) AS cost_types (cost_type)
    WHERE NOT controllable.is_provision_utilisation
),

amounts AS (
    SELECT
        group_code,
        fy,
        control_budget,
        cost_type,
        fiscal_month,
        SUM(amount_gbp) FILTER (WHERE is_final AND NOT is_provision_utilisation) AS amount_final_gbp,
        SUM(amount_gbp) FILTER (WHERE is_first_march_actual AND NOT is_provision_utilisation)
            AS amount_first_reported_gbp,
        SUM(amount_gbp) FILTER (
            WHERE is_first_march_actual AND NOT is_provision_utilisation AND is_esa_p2
        ) AS amount_first_reported_esa_p2_gbp,
        SUM(amount_gbp) FILTER (
            WHERE is_first_march_actual AND is_provision_utilisation
        ) AS amount_first_reported_utilisation_gbp,
        SUM(amount_gbp) FILTER (
            WHERE is_first_march_actual AND NOT is_provision_utilisation AND is_unclassified_income
        ) AS amount_first_reported_unclassified_income_gbp
    FROM controllable
    GROUP BY
        group_code,
        fy,
        control_budget,
        cost_type,
        fiscal_month
)

SELECT
    slices.group_code,
    slices.fy,
    slices.control_budget,
    slices.cost_type,
    reported_months.fiscal_month,
    CASE
        WHEN reported_months.is_in_final THEN COALESCE(amounts.amount_final_gbp, 0)
    END AS amount_final_gbp,
    CASE
        WHEN reported_months.is_in_first_reported THEN COALESCE(amounts.amount_first_reported_gbp, 0)
    END AS amount_first_reported_gbp,
    CASE
        WHEN reported_months.is_in_first_reported THEN COALESCE(amounts.amount_first_reported_esa_p2_gbp, 0)
    END AS amount_first_reported_esa_p2_gbp,
    CASE
        WHEN reported_months.is_in_first_reported
            THEN COALESCE(amounts.amount_first_reported_utilisation_gbp, 0)
    END AS amount_first_reported_utilisation_gbp,
    CASE
        WHEN reported_months.is_in_first_reported
            THEN COALESCE(amounts.amount_first_reported_unclassified_income_gbp, 0)
    END AS amount_first_reported_unclassified_income_gbp
FROM slices
INNER JOIN reported_months
    ON slices.group_code = reported_months.group_code
    AND slices.fy = reported_months.fy
LEFT JOIN amounts
    ON slices.group_code = amounts.group_code
    AND slices.fy = amounts.fy
    AND slices.control_budget = amounts.control_budget
    AND slices.cost_type = amounts.cost_type
    AND reported_months.fiscal_month = amounts.fiscal_month
