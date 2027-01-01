SELECT
    group_code,
    fy,
    CAST((MONTH(spend_month) + 8) % 12 + 1 AS INTEGER) AS fiscal_month,
    recipient_sector,
    is_public_sector,
    CAST(amount_gbp AS DOUBLE) / 1e6 AS amount_m,
    line_count
FROM READ_PARQUET('${release_dir}/warehouse__mart_transfers.parquet')
