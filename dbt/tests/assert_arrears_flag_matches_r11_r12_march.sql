-- ADR 0006 rule 3.2 and section 7: the arrears flag on mart_phasing agrees with a direct check of
-- R11 and R12 March on the controllable RDEL slice (equal within £0.1m, with both returns kept by
-- the null rule), and an arrears group-year has no first-reported values.
WITH march AS (
    SELECT
        resolved.fy,
        resolved.group_code,
        SUM(resolved.amount_gbp) FILTER (WHERE resolved.return_no = 11) AS mar_r11_gbp,
        SUM(resolved.amount_gbp) FILTER (WHERE resolved.return_no = 12) AS mar_r12_gbp
    FROM {{ ref('int_oscar_status_resolved') }} AS resolved
    INNER JOIN {{ ref('account_flags') }} AS flags
        ON resolved.account_code = flags.account_code
    WHERE resolved.return_no IN (11, 12)
        AND resolved.fiscal_month = 12
        AND resolved.control_budget = 'RDEL'
        AND NOT flags.is_non_cash
        AND NOT flags.is_provision_utilisation
    GROUP BY
        resolved.fy,
        resolved.group_code
),

both_returns_kept AS (
    SELECT
        fy,
        group_code
    FROM {{ ref('int_oscar_return_dept') }}
    WHERE return_no IN (11, 12)
        AND NOT is_null_return
    GROUP BY
        fy,
        group_code
    HAVING COUNT(*) = 2
),

expected AS (
    SELECT
        both_returns_kept.fy,
        both_returns_kept.group_code,
        ABS(COALESCE(march.mar_r12_gbp, 0) - COALESCE(march.mar_r11_gbp, 0)) <= 100000 AS is_arrears
    FROM both_returns_kept
    LEFT JOIN march
        ON both_returns_kept.fy = march.fy
        AND both_returns_kept.group_code = march.group_code
)

SELECT
    phasing.fy,
    phasing.group_code,
    phasing.is_arrears,
    expected.is_arrears AS expected_is_arrears
FROM {{ ref('mart_phasing') }} AS phasing
LEFT JOIN expected
    ON phasing.fy = expected.fy
    AND phasing.group_code = expected.group_code
WHERE phasing.control_budget = 'RDEL'
    AND phasing.cost_type = 'all'
    AND (
        phasing.is_arrears IS DISTINCT FROM COALESCE(expected.is_arrears, FALSE)
        OR (
            phasing.is_arrears
            AND (
                phasing.mar_first_reported_gbp IS NOT NULL
                OR phasing.march_index_first_reported IS NOT NULL
                OR phasing.march_revision_share IS NOT NULL
                OR phasing.non_pay_specific_march_excess_first_reported IS NOT NULL
            )
        )
    )
