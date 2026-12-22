-- ADR 0006 rule 3.3 and section 7: an entirely Locked final return means the year is closed, not
-- that its figures are unusable. A group whose final return is entirely Locked keeps its final
-- March wherever that return has controllable RDEL rows for March.
WITH locked_final AS (
    SELECT DISTINCT
        resolved.fy,
        resolved.group_code
    FROM {{ ref('int_oscar_status_resolved') }} AS resolved
    INNER JOIN {{ ref('release_calendar') }} AS calendar
        ON resolved.fy = calendar.fy
        AND resolved.return_no = calendar.return_no
    INNER JOIN {{ ref('int_oscar_return_dept') }} AS group_return
        ON resolved.fy = group_return.fy
        AND resolved.group_code = group_return.group_code
        AND resolved.return_no = group_return.return_no
    INNER JOIN {{ ref('account_flags') }} AS flags
        ON resolved.account_code = flags.account_code
    WHERE calendar.is_final
        AND group_return.is_all_locked
        AND resolved.control_budget = 'RDEL'
        AND resolved.fiscal_month = 12
        AND NOT flags.is_non_cash
        AND NOT flags.is_provision_utilisation
)

SELECT
    locked_final.fy,
    locked_final.group_code
FROM locked_final
LEFT JOIN {{ ref('mart_phasing') }} AS phasing
    ON locked_final.fy = phasing.fy
    AND locked_final.group_code = phasing.group_code
    AND phasing.control_budget = 'RDEL'
    AND phasing.cost_type = 'all'
WHERE phasing.mar_gbp IS NULL
