-- Each named department's categories, plus the pooled rows as group_code 'all'
SELECT
    group_code,
    fy,
    category,
    display_order,
    is_complete_year,
    is_covid_regime,
    march_gbp::DOUBLE / 1e6 AS march_m,
    run_rate_gbp / 1e6 AS run_rate_m,
    k20_march_index,
    march_excess_gbp / 1e6 AS march_excess_m,
    department_march_excess_gbp / 1e6 AS total_march_excess_m,
    k20_contribution,
    large_payments_march,
    large_payments_apr_feb
FROM READ_PARQUET('${release_dir}/warehouse__mart_march_detail.parquet')
UNION ALL
SELECT
    'all' AS group_code,
    fy,
    category,
    display_order,
    TRUE AS is_complete_year,
    is_covid_regime,
    march_gbp::DOUBLE / 1e6 AS march_m,
    run_rate_gbp / 1e6 AS run_rate_m,
    k20_march_index,
    march_excess_gbp / 1e6 AS march_excess_m,
    total_march_excess_gbp / 1e6 AS total_march_excess_m,
    k20_contribution,
    large_payments_march,
    large_payments_apr_feb
FROM READ_PARQUET('${release_dir}/warehouse__mart_march_detail_pooled.parquet')
