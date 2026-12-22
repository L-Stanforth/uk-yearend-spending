-- One row per departmental group, FY and return published that year. Null rule (ADR 0005 rule 3,
-- scoped by ADR 0006 rule 3.3): a group that is missing, all zero or entirely Locked in an in-year
-- return (R0 to R12) gets null values for that return, never 0 and never the Locked figures. An
-- entirely Locked final return (R13) is valid: the year is closed.
-- Arrears (ADR 0006 rule 3.2): a group whose R12 March on the controllable RDEL slice equals its R11
-- March, within £0.1m, still had a forecast for March in R12, so its first-reported March isn't an
-- actual. The flag sits on the R12 row. It stands in for the release calendar's arrears override.
WITH group_returns AS (
    SELECT
        group_code,
        fy,
        return_no,
        COUNT(*) AS row_count,
        COUNT(*) FILTER (WHERE status_code = 'LOCKED') AS locked_row_count,
        BOOL_AND(amount_gbp = 0) AS is_all_zero
    FROM {{ ref('int_oscar_status_resolved') }}
    WHERE version_kind = 'return'
    GROUP BY
        group_code,
        fy,
        return_no
),

year_groups AS (
    SELECT DISTINCT
        group_code,
        fy
    FROM {{ ref('int_oscar_status_resolved') }}
),

-- A return nobody filed that year isn't published at all (2021-22 and 2025-26 have no R0 file)
year_returns AS (
    SELECT DISTINCT
        fy,
        return_no
    FROM group_returns
),

march_rdel AS (
    SELECT
        resolved.group_code,
        resolved.fy,
        resolved.return_no,
        SUM(resolved.amount_gbp) AS mar_rdel_gbp
    FROM {{ ref('int_oscar_status_resolved') }} AS resolved
    INNER JOIN {{ ref('account_flags') }} AS flags
        ON resolved.account_code = flags.account_code
    WHERE resolved.version_kind = 'return'
        AND resolved.return_no IN (11, 12)
        AND resolved.fiscal_month = 12
        AND resolved.control_budget = 'RDEL'
        AND NOT flags.is_non_cash
        AND NOT flags.is_provision_utilisation
    GROUP BY
        resolved.group_code,
        resolved.fy,
        resolved.return_no
),

flagged AS (
    SELECT
        year_groups.group_code,
        year_groups.fy,
        year_returns.return_no,
        COALESCE(group_returns.row_count, 0) AS row_count,
        COALESCE(group_returns.locked_row_count, 0) AS locked_row_count,
        group_returns.group_code IS NULL AS is_missing,
        COALESCE(group_returns.locked_row_count = group_returns.row_count, FALSE) AS is_all_locked,
        COALESCE(group_returns.is_all_zero, FALSE) AS is_all_zero
    FROM year_groups
    INNER JOIN year_returns
        ON year_groups.fy = year_returns.fy
    LEFT JOIN group_returns
        ON year_groups.group_code = group_returns.group_code
        AND year_groups.fy = group_returns.fy
        AND year_returns.return_no = group_returns.return_no
),

null_rule AS (
    SELECT
        group_code,
        fy,
        return_no,
        row_count,
        locked_row_count,
        is_missing,
        is_all_locked,
        is_all_zero,
        return_no <= 12 AND (is_missing OR is_all_locked OR is_all_zero) AS is_null_return
    FROM flagged
)

SELECT
    null_rule.group_code,
    null_rule.fy,
    null_rule.return_no,
    null_rule.row_count,
    null_rule.locked_row_count,
    null_rule.is_missing,
    null_rule.is_all_locked,
    null_rule.is_all_zero,
    null_rule.is_null_return,
    -- Both returns must survive the null rule to be compared. A reported return with no RDEL March
    -- rows has a March of zero, as in int_oscar_month_outturn.
    COALESCE(
        null_rule.return_no = 12
        AND NOT null_rule.is_null_return
        AND NOT previous_return.is_null_return
        AND ABS(COALESCE(march.mar_rdel_gbp, 0) - COALESCE(previous_march.mar_rdel_gbp, 0)) <= 100000,
        FALSE
    ) AS is_arrears
FROM null_rule
LEFT JOIN null_rule AS previous_return
    ON null_rule.group_code = previous_return.group_code
    AND null_rule.fy = previous_return.fy
    AND previous_return.return_no = 11
LEFT JOIN march_rdel AS march
    ON null_rule.group_code = march.group_code
    AND null_rule.fy = march.fy
    AND null_rule.return_no = march.return_no
LEFT JOIN march_rdel AS previous_march
    ON null_rule.group_code = previous_march.group_code
    AND null_rule.fy = previous_march.fy
    AND previous_march.return_no = 11
