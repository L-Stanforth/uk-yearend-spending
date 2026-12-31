SELECT
    scope,
    fy,
    departments,
    is_covid_regime,
    hhi_march,
    hhi_apr_feb_mean,
    k21_delta_hhi,
    hhi_apr_feb_pooled,
    suppliers_march,
    suppliers_apr_feb_mean,
    k25_classified_share
FROM READ_PARQUET('${release_dir}/warehouse__mart_concentration.parquet')
