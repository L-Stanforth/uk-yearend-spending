-- The named departments pooled by year and control budget, as the semantic layer pools K03:
-- March and run rate summed only over departments whose March index is defined (ADR 0020)
SELECT
    fy,
    control_budget,
    COUNT(march_index) AS departments,
    BOOL_OR(is_covid_regime) AS is_covid_regime,
    SUM(mar_gbp) FILTER (WHERE march_index IS NOT NULL)
    / SUM(run_rate_gbp) FILTER (WHERE march_index IS NOT NULL) AS march_index,
    SUM(march_excess_gbp) FILTER (WHERE march_index IS NOT NULL) / 1e6 AS march_excess_m
FROM READ_PARQUET('${release_dir}/warehouse__mart_phasing.parquet')
WHERE is_named_10
    AND cost_type = 'all'
GROUP BY
    fy,
    control_budget
