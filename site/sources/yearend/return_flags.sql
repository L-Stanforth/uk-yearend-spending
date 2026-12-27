SELECT
    group_code,
    fy,
    return_no,
    is_missing,
    is_all_locked,
    is_all_zero,
    is_null_return,
    is_arrears
FROM read_parquet('${release_dir}/warehouse__int_oscar_return_dept.parquet')
WHERE is_null_return OR is_arrears
