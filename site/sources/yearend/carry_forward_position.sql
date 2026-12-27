SELECT
    group_code,
    fy,
    forecast_underspend_at_r_se_gbp / 1e6 AS forecast_underspend_at_r_se_m,
    carry_forward_limit_gbp / 1e6 AS carry_forward_limit_m,
    is_above_limit
FROM READ_PARQUET('${release_dir}/warehouse__int_wording_rule_department_year.parquet')
