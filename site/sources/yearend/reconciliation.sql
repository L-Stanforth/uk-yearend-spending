SELECT
    release,
    publication,
    is_headline,
    department,
    group_codes,
    is_named_10,
    fy,
    control_budget,
    oscar_gbp::DOUBLE / 1e6 AS oscar_m,
    oscar_unconfirmed_gbp::DOUBLE / 1e6 AS oscar_unconfirmed_m,
    pesa_gbp::DOUBLE / 1e6 AS published_m,
    difference_gbp::DOUBLE / 1e6 AS difference_m,
    difference_pct,
    tolerance_gbp::DOUBLE / 1e6 AS tolerance_m,
    is_within_tolerance,
    known_difference
FROM READ_PARQUET('${release_dir}/warehouse__mart_reconciliation.parquet')
