-- K16 forecast funnel (doc 03 Q3): bias and MAPE by horizon over every measured department-year
-- (included groups only), per group and pooled for all included groups and the named 10. Bias is
-- the mean of K15, MAPE the mean of |K15|, over non-null values; n is shown with every point. The
-- sums are kept so another pooling can be recomputed; K16 itself is a mean of ratios by definition.
WITH measured AS (
    SELECT
        group_code,
        is_named_10,
        control_budget,
        horizon_months,
        error_share,
        abs_error_share
    FROM {{ ref('mart_forecast_accuracy') }}
    WHERE is_included
        AND error_share IS NOT NULL
),

pooled AS (
    SELECT
        group_code,
        'group' AS pool,
        control_budget,
        horizon_months,
        COUNT(*) AS department_years,
        SUM(error_share) AS error_share_sum,
        SUM(abs_error_share) AS abs_error_share_sum
    FROM measured
    GROUP BY
        group_code,
        control_budget,
        horizon_months
    UNION ALL
    SELECT
        'all' AS group_code,
        'all_included' AS pool,
        control_budget,
        horizon_months,
        COUNT(*) AS department_years,
        SUM(error_share) AS error_share_sum,
        SUM(abs_error_share) AS abs_error_share_sum
    FROM measured
    GROUP BY
        control_budget,
        horizon_months
    UNION ALL
    SELECT
        'named_10' AS group_code,
        'named_10' AS pool,
        control_budget,
        horizon_months,
        COUNT(*) AS department_years,
        SUM(error_share) AS error_share_sum,
        SUM(abs_error_share) AS abs_error_share_sum
    FROM measured
    WHERE is_named_10
    GROUP BY
        control_budget,
        horizon_months
)

SELECT
    group_code,
    pool,
    control_budget,
    horizon_months,
    department_years,
    error_share_sum,
    abs_error_share_sum,
    error_share_sum / department_years AS bias,
    abs_error_share_sum / department_years AS mape
FROM pooled
