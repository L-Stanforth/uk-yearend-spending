{{ config(severity = 'warn') }}
-- K24: lists every department, FY and control total where latest-release OSCAR outturn misses the
-- published figure by more than ±1% or £50m (ADR 0003 C4), for each edition, unless k24_known_differences
-- explains it (ADR 0015). A breach goes on the data and method page; it doesn't fail the build (ADR 0003).
SELECT
    publication,
    department,
    fy,
    control_budget,
    oscar_gbp,
    pesa_gbp,
    difference_gbp,
    difference_pct
FROM {{ ref('mart_reconciliation') }}
WHERE NOT is_within_tolerance
    AND known_difference IS NULL
