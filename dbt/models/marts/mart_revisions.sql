-- K29 revision to reported actuals (doc 03 Q3) per departmental group, FY, control budget and
-- month: the final return's (R13) controllable spend less the month's first-reported value, over
-- |final|. A month is first reported in the earliest return whose release-calendar months of outturn
-- include it. That return must survive the missing-return rule and, for its control budget, the
-- implausible-return rule (ADR 0022, ADR 0037). The department-year must not be in arrears, because
-- a department a month behind reports each month's actual one return later (ADR 0006 rule 3.2).
-- Otherwise K29 is null.
WITH month_rows AS (
    SELECT
        resolved.group_code,
        resolved.fy,
        resolved.control_budget,
        resolved.return_no,
        resolved.fiscal_month,
        SUM(resolved.amount_gbp) AS amount_gbp
    FROM {{ ref('int_oscar_status_resolved') }} AS resolved
    INNER JOIN {{ ref('account_flags') }} AS flags
        ON resolved.account_code = flags.account_code
    WHERE resolved.version_kind = 'return'
        AND resolved.control_budget IN ('RDEL', 'CDEL')
        AND resolved.fiscal_month BETWEEN 1 AND 12
        AND NOT flags.is_non_cash
        AND NOT flags.is_provision_utilisation
    GROUP BY
        resolved.group_code,
        resolved.fy,
        resolved.control_budget,
        resolved.return_no,
        resolved.fiscal_month
),

-- Every slice a group reported in any return that year; a reported month with no rows is zero
slices AS (
    SELECT DISTINCT
        group_code,
        fy,
        control_budget
    FROM month_rows
),

first_reported_returns AS (
    SELECT
        calendar.fy,
        calendar_month.fiscal_month,
        MIN(calendar.return_no) AS return_no
    FROM {{ ref('release_calendar') }} AS calendar
    CROSS JOIN RANGE(1, 13) AS calendar_month (fiscal_month)
    WHERE calendar.months_outturn >= calendar_month.fiscal_month
        AND calendar.return_no <= 12
        -- A return nobody filed that year isn't published (int_oscar_return_dept)
        AND EXISTS (
            SELECT 1
            FROM {{ ref('int_oscar_return_dept') }} AS published
            WHERE published.fy = calendar.fy
                AND published.return_no = calendar.return_no
        )
    GROUP BY
        calendar.fy,
        calendar_month.fiscal_month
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
),

months AS (
    SELECT
        slices.group_code,
        slices.fy,
        slices.control_budget,
        first_reported.fiscal_month,
        first_reported.return_no AS first_reported_return_no,
        COALESCE(arrears.is_arrears, FALSE) AS is_arrears,
        CASE
            WHEN
                NOT first_return.is_null_return
                AND NOT COALESCE(implausible.is_implausible, FALSE)
                AND NOT COALESCE(arrears.is_arrears, FALSE)
                THEN COALESCE(first_value.amount_gbp, 0)
        END AS first_reported_gbp,
        CASE WHEN NOT final_return.is_missing THEN COALESCE(final_value.amount_gbp, 0) END AS final_gbp
    FROM slices
    INNER JOIN first_reported_returns AS first_reported
        ON slices.fy = first_reported.fy
    INNER JOIN {{ ref('int_oscar_return_dept') }} AS first_return
        ON slices.group_code = first_return.group_code
        AND slices.fy = first_return.fy
        AND first_reported.return_no = first_return.return_no
    LEFT JOIN {{ ref('int_oscar_return_dept') }} AS final_return
        ON slices.group_code = final_return.group_code
        AND slices.fy = final_return.fy
        AND final_return.return_no = 13
    LEFT JOIN {{ ref('int_oscar_return_implausible') }} AS implausible
        ON slices.group_code = implausible.group_code
        AND slices.fy = implausible.fy
        AND slices.control_budget = implausible.control_budget
        AND first_reported.return_no = implausible.return_no
    LEFT JOIN arrears
        ON slices.group_code = arrears.group_code
        AND slices.fy = arrears.fy
    LEFT JOIN month_rows AS first_value
        ON slices.group_code = first_value.group_code
        AND slices.fy = first_value.fy
        AND slices.control_budget = first_value.control_budget
        AND first_reported.return_no = first_value.return_no
        AND first_reported.fiscal_month = first_value.fiscal_month
    LEFT JOIN month_rows AS final_value
        ON slices.group_code = final_value.group_code
        AND slices.fy = final_value.fy
        AND slices.control_budget = final_value.control_budget
        AND final_value.return_no = 13
        AND first_reported.fiscal_month = final_value.fiscal_month
)

SELECT
    months.group_code,
    months.fy,
    months.control_budget,
    months.fiscal_month,
    included.is_included,
    included.is_named_10,
    months.first_reported_return_no,
    months.is_arrears,
    months.first_reported_gbp,
    months.final_gbp,
    months.final_gbp - months.first_reported_gbp AS revision_gbp,
    ABS(months.final_gbp) AS abs_final_gbp,
    (months.final_gbp - months.first_reported_gbp) / NULLIF(ABS(months.final_gbp), 0) AS revision_share
FROM months
LEFT JOIN {{ ref('included_groups') }} AS included
    ON months.group_code = included.group_code
    AND months.fy = included.fy
