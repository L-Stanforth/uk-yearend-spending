-- Era cross-check (doc 03 K01): where both eras hold a year's final return (2021-22), the in-year
-- R13 should agree with OSCAR I's R13 for every departmental group, control budget and month of
-- controllable spend, within ±1% or £50m, whichever is larger (ADR 0003 C4). OSCAR I's Period 0
-- has no in-year counterpart, so only months 1 to 12 are compared. Only Confirmed and Locked rows
-- are summed on both sides, the figures the status rule keeps.
WITH final_return AS (
    SELECT
        oscar.source_era,
        oscar.fy,
        oscar.group_code,
        oscar.control_budget,
        oscar.fiscal_month,
        SUM(oscar.amount_gbp) AS amount_gbp
    FROM {{ ref('stg_oscar') }} AS oscar
    INNER JOIN {{ ref('release_calendar') }} AS calendar
        ON oscar.fy = calendar.fy
        AND oscar.return_no = calendar.return_no
    INNER JOIN {{ ref('account_flags') }} AS flags
        ON oscar.account_code = flags.account_code
    WHERE calendar.is_final
        AND oscar.control_budget IN ('RDEL', 'CDEL')
        AND oscar.fiscal_month BETWEEN 1 AND 12
        AND oscar.status_code IN ('CONFIRMED', 'LOCKED')
        AND NOT flags.is_non_cash
        AND NOT flags.is_provision_utilisation
    GROUP BY
        oscar.source_era,
        oscar.fy,
        oscar.group_code,
        oscar.control_budget,
        oscar.fiscal_month
),

years_in_both_eras AS (
    SELECT fy
    FROM final_return
    GROUP BY fy
    HAVING COUNT(DISTINCT source_era) = 2
),

compared AS (
    SELECT
        fy,
        group_code,
        control_budget,
        fiscal_month,
        -- A slice one era doesn't have counts as zero there
        COALESCE(SUM(amount_gbp) FILTER (WHERE source_era = 'oscar1'), 0) AS amount_oscar1_gbp,
        COALESCE(SUM(amount_gbp) FILTER (WHERE source_era = 'oscar2_inyear'), 0) AS amount_inyear_gbp
    FROM final_return
    WHERE fy IN (SELECT years_in_both_eras.fy FROM years_in_both_eras)
    GROUP BY
        fy,
        group_code,
        control_budget,
        fiscal_month
)

SELECT
    compared.fy,
    compared.group_code,
    compared.control_budget,
    compared.fiscal_month,
    included.is_included,
    compared.amount_oscar1_gbp,
    compared.amount_inyear_gbp,
    compared.amount_inyear_gbp - compared.amount_oscar1_gbp AS difference_gbp,
    GREATEST(50000000, 0.01 * ABS(compared.amount_oscar1_gbp)) AS tolerance_gbp,
    (
        ABS(compared.amount_inyear_gbp - compared.amount_oscar1_gbp)
        <= GREATEST(50000000, 0.01 * ABS(compared.amount_oscar1_gbp))
    ) AS is_within_tolerance
FROM compared
LEFT JOIN {{ ref('included_groups') }} AS included
    ON compared.fy = included.fy
    AND compared.group_code = included.group_code
