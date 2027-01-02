SELECT
    group_code,
    fy,
    control_budget,
    cost_type,
    is_named_10,
    is_covid_regime,
    is_arrears,
    apr_gbp::DOUBLE / 1e6 AS apr_m,
    may_gbp::DOUBLE / 1e6 AS may_m,
    jun_gbp::DOUBLE / 1e6 AS jun_m,
    jul_gbp::DOUBLE / 1e6 AS jul_m,
    aug_gbp::DOUBLE / 1e6 AS aug_m,
    sep_gbp::DOUBLE / 1e6 AS sep_m,
    oct_gbp::DOUBLE / 1e6 AS oct_m,
    nov_gbp::DOUBLE / 1e6 AS nov_m,
    dec_gbp::DOUBLE / 1e6 AS dec_m,
    jan_gbp::DOUBLE / 1e6 AS jan_m,
    feb_gbp::DOUBLE / 1e6 AS feb_m,
    mar_gbp::DOUBLE / 1e6 AS mar_m,
    run_rate_gbp / 1e6 AS run_rate_m,
    mar_first_reported_gbp::DOUBLE / 1e6 AS mar_first_reported_m,
    run_rate_first_reported_gbp / 1e6 AS run_rate_first_reported_m,
    march_index,
    march_index_first_reported,
    march_excess_gbp / 1e6 AS march_excess_m,
    march_share,
    march_revision_share,
    non_pay_specific_march_excess,
    non_pay_specific_march_excess_first_reported,
    period_0_share,
    late_spend_up_share,
    -- Why an index is null. A pay or non-pay slice under the floor says so, whatever the sign of its March.
    -- The floor is mart_phasing's: the larger of £2m a month and 5% of the group's RDEL run rate (ADR 0012)
    CASE
        WHEN march_index IS NOT NULL THEN NULL
        WHEN run_rate_gbp IS NULL OR mar_gbp IS NULL THEN 'n/a: months missing'
        WHEN cost_type <> 'all' AND run_rate_gbp <= 0 THEN 'n/a: run rate ≤ 0'
        WHEN cost_type <> 'all' AND run_rate_gbp < GREATEST(
                2000000, 0.05 * MAX(CASE WHEN cost_type = 'all' THEN run_rate_gbp END) OVER group_year
            )
            THEN 'n/a: ' || cost_type || ' too small'
        WHEN mar_gbp <= 0 THEN 'n/a: net credit in March'
        ELSE 'n/a: run rate ≤ 0'
    END AS march_index_note,
    CASE
        WHEN march_index_first_reported IS NOT NULL THEN NULL
        WHEN is_arrears THEN 'n/a: in arrears'
        WHEN run_rate_first_reported_gbp IS NULL OR mar_first_reported_gbp IS NULL THEN 'n/a: no usable R12'
        WHEN cost_type <> 'all' AND run_rate_first_reported_gbp <= 0 THEN 'n/a: run rate ≤ 0'
        WHEN cost_type <> 'all' AND run_rate_first_reported_gbp < GREATEST(
                2000000,
                0.05 * MAX(CASE WHEN cost_type = 'all' THEN run_rate_first_reported_gbp END) OVER group_year
            )
            THEN 'n/a: ' || cost_type || ' too small'
        WHEN mar_first_reported_gbp <= 0 THEN 'n/a: net credit in March'
        ELSE 'n/a: run rate ≤ 0'
    END AS march_index_first_reported_note
FROM READ_PARQUET('${release_dir}/warehouse__mart_phasing.parquet')
WHERE is_included
WINDOW group_year AS (PARTITION BY group_code, fy, control_budget)
