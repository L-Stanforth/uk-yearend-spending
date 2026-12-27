SELECT
    variant,
    above_count,
    at_or_below_count,
    above_excess,
    below_excess,
    excess_gap,
    is_behaviour_wording_allowed,
    wording
FROM READ_PARQUET('${release_dir}/warehouse__mart_wording_rule.parquet')
