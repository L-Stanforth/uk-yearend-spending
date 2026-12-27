SELECT
    group_code,
    pool,
    control_budget,
    horizon_months,
    department_years,
    bias,
    mape
FROM READ_PARQUET('${release_dir}/warehouse__mart_forecast_funnel.parquet')
