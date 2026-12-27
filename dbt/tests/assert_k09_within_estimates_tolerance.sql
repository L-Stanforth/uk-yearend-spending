{{ config(severity = 'warn') }}
-- K09: lists every named department, plan year and published measure where the OSCAR plan as at
-- Supplementary Estimates misses the limit HM Treasury published there by more than ±1% or £50m
-- (ADR 0023). mart_budget_outturn nulls K11 to K13 for these; the list goes on the data and method
-- page and doesn't fail the build.
SELECT
    fy,
    group_code,
    measure,
    published_department,
    published_gbp,
    oscar_gbp,
    difference_gbp,
    difference_share
FROM {{ ref('mart_budget_benchmark') }}
WHERE NOT is_within_tolerance
