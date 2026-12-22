-- One row per departmental group, FY and return published that year. Null rule (ADR 0005 rule 3,
-- scoped by ADR 0006 rule 3.3): a group that is missing, all zero or entirely Locked in an in-year
-- return (R0 to R12) gets null values for that return, never 0 and never the Locked figures. An
-- entirely Locked final return (R13) is valid: the year is closed.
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
)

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
