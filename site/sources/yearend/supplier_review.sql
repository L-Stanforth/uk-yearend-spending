SELECT
    group_code,
    suppliers_top,
    suppliers_reviewed,
    k26_reviewed_share,
    value_top_gbp::DOUBLE / 1e6 AS value_top_m
FROM READ_PARQUET('${release_dir}/warehouse__mart_supplier_review.parquet')
