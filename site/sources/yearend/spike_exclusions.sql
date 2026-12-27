SELECT
    variant,
    group_code,
    fy,
    gate_exclusion_reason,
    non_pay_march_index,
    pay_march_index,
    non_pay_mar_gbp::DOUBLE / 1e6 AS non_pay_mar_m,
    non_pay_run_rate_gbp / 1e6 AS non_pay_run_rate_m
FROM READ_PARQUET('${release_dir}/warehouse__int_spike_test_department_year.parquet')
WHERE gate_exclusion_reason IS NOT NULL
