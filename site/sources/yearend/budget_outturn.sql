SELECT
    group_code,
    fy,
    control_budget,
    is_named_10,
    plan_check,
    plan_gbp / 1e6 AS plan_m,
    outturn_gbp / 1e6 AS outturn_m,
    underspend_gbp / 1e6 AS underspend_m,
    positive_plan_gbp / 1e6 AS positive_plan_m,
    underspend_share,
    carry_forward_taken_gbp / 1e6 AS carry_forward_taken_m,
    carry_forward_in_gbp / 1e6 AS carry_forward_in_m,
    net_carry_forward_gbp / 1e6 AS net_carry_forward_m,
    underspend_before_carry_forward_gbp / 1e6 AS underspend_before_carry_forward_m,
    carry_forward_rate,
    carry_forward_limit_gbp / 1e6 AS carry_forward_limit_m,
    limit_used_share
FROM READ_PARQUET('${release_dir}/warehouse__mart_budget_outturn.parquet')
WHERE is_included
