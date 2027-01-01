SELECT
    group_code,
    fy,
    months_expected,
    months_covered,
    k23_coverage,
    months_missing,
    spend_value_gbp::DOUBLE / 1e6 AS spend_value_m,
    k25_classified_share
FROM READ_PARQUET('${release_dir}/warehouse__mart_data_quality.parquet')
