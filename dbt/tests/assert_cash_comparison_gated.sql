-- K28 gate (ADR 0030): lists every department-year that shows a cash or accruals index while its
-- coverage is outside 0.5 to 2.0 or a side lacks twelve months, or whose status disagrees with K28.
SELECT
    group_code,
    fy,
    k28_coverage,
    coverage_status,
    k07_cash_march_index,
    k08_cash_april_index,
    k30_accruals_march_index
FROM {{ ref('mart_cash_comparison') }}
WHERE (
    NOT is_comparable
    AND (
        k07_cash_march_index IS NOT NULL
        OR k08_cash_april_index IS NOT NULL
        OR k30_accruals_march_index IS NOT NULL
        OR k30_with_utilisation_march_index IS NOT NULL
    )
)
OR (is_comparable AND (k28_coverage NOT BETWEEN 0.5 AND 2.0 OR cash_months < 12 OR accruals_months < 12))
