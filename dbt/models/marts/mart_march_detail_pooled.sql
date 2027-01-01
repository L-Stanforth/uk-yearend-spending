-- K20 and K22 for all the named departments together, per category and FY (ADR 0031): page 5's
-- "all departments" view. Only department-years with a complete year of files (K23 = 1) are pooled.
-- The index counts only the departments where the category's index is defined, as the MetricFlow
-- metric pools it (ADR 0020). Excess adds up, so contribution is the pooled category excess over
-- the pooled excess of every category, null unless that's > 0.
WITH pooled AS (
    SELECT
        fy,
        category,
        MIN(display_order) AS display_order,
        COUNT(*) AS departments,
        SUM(march_gbp) AS march_gbp,
        SUM(run_rate_gbp) AS run_rate_gbp,
        SUM(march_gbp) FILTER (WHERE k20_march_index IS NOT NULL) AS index_march_gbp,
        SUM(run_rate_gbp) FILTER (WHERE k20_march_index IS NOT NULL) AS index_run_rate_gbp,
        SUM(march_excess_gbp) AS march_excess_gbp,
        SUM(large_payments_march) AS large_payments_march,
        SUM(large_payments_apr_feb) AS large_payments_apr_feb
    FROM {{ ref('mart_march_detail') }}
    WHERE is_complete_year
    GROUP BY
        fy,
        category
),

totals AS (
    SELECT
        *,
        SUM(march_excess_gbp) OVER (PARTITION BY fy) AS total_march_excess_gbp
    FROM pooled
)

SELECT
    fy,
    category,
    display_order,
    departments,
    {{ is_covid_regime('fy') }} AS is_covid_regime,
    march_gbp,
    run_rate_gbp,
    index_march_gbp,
    index_run_rate_gbp,
    index_march_gbp / index_run_rate_gbp AS k20_march_index,
    march_excess_gbp,
    total_march_excess_gbp,
    CASE
        WHEN total_march_excess_gbp > 0 THEN march_excess_gbp / total_march_excess_gbp
    END AS k20_contribution,
    large_payments_march,
    large_payments_apr_feb
FROM totals
