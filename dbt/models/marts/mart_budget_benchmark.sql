-- K09 benchmark: OSCAR plans as at Supplementary Estimates against the limits HM Treasury published
-- in each year's Supplementary Estimates (estimates_limits), for the named 10. Within tolerance
-- means within ±1% of the published figure or £50m, whichever is larger, as K24 uses.
-- 2016-17 to 2019-20 publish RDEL including depreciation; 2020-21 and 2021-22 also excluding it.
WITH plans AS (
    SELECT
        group_code,
        fy,
        SUM(amount_gbp) FILTER (WHERE control_budget = 'RDEL') AS rdel_total_gbp,
        SUM(amount_gbp) FILTER (WHERE control_budget = 'RDEL' AND NOT is_depreciation_ringfence)
            AS rdel_excluding_depreciation_gbp,
        SUM(amount_gbp) FILTER (WHERE control_budget = 'CDEL') AS cdel_gbp
    FROM {{ ref('fct_budget_annual') }}
    WHERE budget_version = 'plan'
    GROUP BY
        group_code,
        fy
),

measures AS (
    SELECT
        group_code,
        fy,
        'rdel_total' AS measure,
        rdel_total_gbp AS oscar_gbp
    FROM plans
    UNION ALL
    SELECT
        group_code,
        fy,
        'rdel_excluding_depreciation' AS measure,
        rdel_excluding_depreciation_gbp AS oscar_gbp
    FROM plans
    UNION ALL
    SELECT
        group_code,
        fy,
        'cdel' AS measure,
        cdel_gbp AS oscar_gbp
    FROM plans
),

compared AS (
    SELECT
        limits.fy,
        limits.group_code,
        limits.measure,
        CASE limits.measure WHEN 'cdel' THEN 'CDEL' ELSE 'RDEL' END AS control_budget,
        limits.published_department,
        limits.limit_gbp AS published_gbp,
        COALESCE(measures.oscar_gbp, 0) AS oscar_gbp,
        GREATEST(50000000, 0.01 * ABS(limits.limit_gbp)) AS tolerance_gbp,
        limits.source_table,
        limits.location,
        limits.location_number
    FROM {{ ref('estimates_limits') }} AS limits
    LEFT JOIN measures
        ON limits.fy = measures.fy
        AND limits.group_code = measures.group_code
        AND limits.measure = measures.measure
)

SELECT
    fy,
    group_code,
    measure,
    control_budget,
    published_department,
    published_gbp,
    oscar_gbp,
    oscar_gbp - published_gbp AS difference_gbp,
    (oscar_gbp - published_gbp) / NULLIF(published_gbp, 0) AS difference_share,
    tolerance_gbp,
    ABS(oscar_gbp - published_gbp) <= tolerance_gbp AS is_within_tolerance,
    source_table,
    location,
    location_number
FROM compared
