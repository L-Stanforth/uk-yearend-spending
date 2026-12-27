SELECT
    group_code,
    fy,
    control_budget,
    return_no,
    return_label,
    horizon_months,
    is_r_se,
    is_named_10,
    is_covid_regime,
    is_null_return,
    is_implausible,
    forecast_gbp / 1e6 AS forecast_m,
    actual_gbp / 1e6 AS actual_m,
    error_share,
    plan_gbp / 1e6 AS plan_m,
    control_total_forecast_gbp / 1e6 AS control_total_forecast_m,
    forecast_underspend_gbp / 1e6 AS forecast_underspend_m
FROM READ_PARQUET('${release_dir}/warehouse__mart_forecast_accuracy.parquet')
WHERE is_included
