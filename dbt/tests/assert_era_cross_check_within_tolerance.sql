-- Era cross-check: every included group's final-return months agree between OSCAR I and the
-- in-year files within ±1% or £50m (ADR 0003 C4), wherever both eras hold the return.
SELECT
    fy,
    group_code,
    control_budget,
    fiscal_month,
    amount_oscar1_gbp,
    amount_inyear_gbp,
    difference_gbp
FROM {{ ref('int_oscar_era_cross_check') }}
WHERE is_included
    AND NOT is_within_tolerance
