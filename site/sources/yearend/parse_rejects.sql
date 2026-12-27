SELECT
    file_id,
    source_era,
    source_url,
    zip_member,
    return_label,
    rows_read,
    rows_loaded,
    rows_rejected,
    rows_explained,
    rows_unexplained,
    reject_rate
FROM read_parquet('${release_dir}/warehouse__mart_parse_rejects.parquet')
