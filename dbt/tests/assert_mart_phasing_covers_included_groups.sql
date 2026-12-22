-- Every included group with controllable RDEL rows in the final or first-reported return, in a
-- return the null rule keeps and that isn't an R12 in arrears, has exactly one RDEL row per cost
-- type in mart_phasing, so no group drops out unnoticed.
WITH expected AS (
    SELECT DISTINCT
        resolved.fy,
        resolved.group_code
    FROM {{ ref('int_oscar_status_resolved') }} AS resolved
    INNER JOIN {{ ref('release_calendar') }} AS calendar
        ON resolved.fy = calendar.fy
        AND resolved.return_no = calendar.return_no
    INNER JOIN {{ ref('account_flags') }} AS flags
        ON resolved.account_code = flags.account_code
    INNER JOIN {{ ref('included_groups') }} AS included
        ON resolved.fy = included.fy
        AND resolved.group_code = included.group_code
    INNER JOIN {{ ref('int_oscar_return_dept') }} AS group_return
        ON resolved.group_code = group_return.group_code
        AND resolved.fy = group_return.fy
        AND resolved.return_no = group_return.return_no
    WHERE included.is_included
        AND (calendar.is_final OR calendar.is_first_march_actual)
        AND resolved.control_budget = 'RDEL'
        AND NOT group_return.is_null_return
        AND NOT group_return.is_arrears
        AND NOT flags.is_non_cash
        AND NOT flags.is_provision_utilisation
),

actual AS (
    SELECT
        fy,
        group_code,
        COUNT(*) AS cost_type_rows
    FROM {{ ref('mart_phasing') }}
    WHERE control_budget = 'RDEL'
        AND is_included
    GROUP BY
        fy,
        group_code
)

SELECT
    COALESCE(expected.fy, actual.fy) AS fy,
    COALESCE(expected.group_code, actual.group_code) AS group_code,
    actual.cost_type_rows
FROM expected
FULL OUTER JOIN actual
    ON expected.fy = actual.fy
    AND expected.group_code = actual.group_code
WHERE expected.group_code IS NULL
    OR actual.group_code IS NULL
    OR actual.cost_type_rows <> 3
