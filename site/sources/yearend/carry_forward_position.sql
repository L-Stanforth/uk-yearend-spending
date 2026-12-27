SELECT
    group_code,
    fy,
    is_above_limit
FROM READ_PARQUET('${release_dir}/warehouse__int_wording_rule_department_year.parquet')
