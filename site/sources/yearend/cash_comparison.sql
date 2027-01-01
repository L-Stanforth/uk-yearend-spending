SELECT
    group_code,
    fy,
    date_basis,
    coverage_status,
    is_comparable,
    k28_coverage,
    k07_cash_march_index,
    k08_cash_april_index,
    k30_accruals_march_index
FROM READ_PARQUET('${release_dir}/warehouse__mart_cash_comparison.parquet')
