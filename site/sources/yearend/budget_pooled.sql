-- The named departments pooled by year and control total, as the semantic layer pools K11 %:
-- the parts summed only over departments whose underspend share is defined (ADR 0020)
SELECT
    fy,
    control_budget,
    COUNT(underspend_share) AS departments,
    SUM(plan_gbp) FILTER (WHERE underspend_share IS NOT NULL) / 1e6 AS plan_m,
    SUM(underspend_gbp) FILTER (WHERE underspend_share IS NOT NULL) / 1e6 AS underspend_m,
    SUM(underspend_gbp) FILTER (WHERE underspend_share IS NOT NULL)
    / SUM(positive_plan_gbp) FILTER (WHERE underspend_share IS NOT NULL) AS underspend_share
FROM READ_PARQUET('${release_dir}/warehouse__mart_budget_outturn.parquet')
WHERE is_named_10
GROUP BY
    fy,
    control_budget
