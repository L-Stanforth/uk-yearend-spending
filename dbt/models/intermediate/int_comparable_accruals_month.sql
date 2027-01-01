-- Comparable accruals for the matched scope by OSCAR group, FY and fiscal month (doc 03 K28, K30;
-- ADR 0030): the final return's months 1 to 12, RDEL and CDEL, non-pay and cash-backed
-- (is_comparable_to_25k), for the organisations with matched £25k lines that year. Utilisation of
-- provisions stays out (ADR 0009) but is kept apart: those payments are cash, so the comparison is
-- also reported with it added back. A month the group reported holds zero where matched
-- organisations have no rows; a month it didn't report, or a year with no OSCAR, has no row.
WITH matched_organisation AS (
    SELECT DISTINCT
        organisation_code,
        fy
    FROM {{ ref('int_spend_line') }}
    WHERE line_status = 'line'
        AND organisation_code IS NOT NULL
),

amounts AS (
    SELECT
        resolved.group_code,
        resolved.fy,
        resolved.fiscal_month,
        SUM(resolved.amount_gbp) FILTER (WHERE flags.is_comparable_to_25k) AS comparable_gbp,
        SUM(resolved.amount_gbp) FILTER (WHERE flags.is_provision_utilisation) AS utilisation_gbp
    FROM {{ ref('int_oscar_status_resolved') }} AS resolved
    INNER JOIN matched_organisation
        ON resolved.organisation_code = matched_organisation.organisation_code
        AND resolved.fy = matched_organisation.fy
    INNER JOIN {{ ref('release_calendar') }} AS calendar
        ON resolved.fy = calendar.fy
        AND resolved.return_no = calendar.return_no
    INNER JOIN {{ ref('account_flags') }} AS flags
        ON resolved.account_code = flags.account_code
    INNER JOIN {{ ref('int_oscar_return_dept') }} AS group_return
        ON resolved.group_code = group_return.group_code
        AND resolved.fy = group_return.fy
        AND resolved.return_no = group_return.return_no
    WHERE calendar.is_final
        AND NOT group_return.is_null_return
        AND resolved.control_budget IN ('RDEL', 'CDEL')
        AND NOT flags.is_pay
        AND NOT flags.is_non_cash
    GROUP BY
        resolved.group_code,
        resolved.fy,
        resolved.fiscal_month
),

-- The months each group reported in its final return, as int_oscar_month_outturn decides them
reported_months AS (
    SELECT DISTINCT
        group_code,
        fy,
        fiscal_month
    FROM {{ ref('int_oscar_month_outturn') }}
    WHERE amount_final_gbp IS NOT NULL
        AND fiscal_month BETWEEN 1 AND 12
),

matched_group_year AS (
    SELECT DISTINCT
        group_code,
        fy
    FROM {{ ref('int_cash_month') }}
)

SELECT
    reported_months.group_code,
    reported_months.fy,
    reported_months.fiscal_month,
    COALESCE(amounts.comparable_gbp, 0) AS comparable_gbp,
    COALESCE(amounts.utilisation_gbp, 0) AS utilisation_gbp
FROM reported_months
INNER JOIN matched_group_year
    ON reported_months.group_code = matched_group_year.group_code
    AND reported_months.fy = matched_group_year.fy
LEFT JOIN amounts
    ON reported_months.group_code = amounts.group_code
    AND reported_months.fy = amounts.fy
    AND reported_months.fiscal_month = amounts.fiscal_month
