-- Budget against outturn (doc 03 Q2) per departmental group, control total and plan year: K09 to
-- K13 on RDEL excluding depreciation and CDEL. Ratios keep their numerator and denominator
-- (ADR 0004) and are null where the plan isn't positive. plan_check says whether K09 matched the
-- limits published in the Supplementary Estimates (mart_budget_benchmark, named 10 only); where it
-- didn't, K11 to K13 are null, because the plan can't be trusted. Covers every group with a plan or
-- outturn; filter on is_included as the other accruals questions do.
-- K13's use of limit is the net carry-forward (doc 03's −Σ TYPE_BUDEX: surrendered this year less
-- brought in from last year) over the limit, because the Budget Exchange limit caps the net amount
-- (Consolidated Budgeting Guidance §2.9).
WITH budget AS (
    SELECT
        group_code,
        fy,
        control_budget,
        SUM(amount_gbp) FILTER (WHERE budget_version = 'plan') AS plan_gbp,
        SUM(amount_gbp) FILTER (WHERE budget_version = 'outturn') AS outturn_gbp,
        -- Positive = surrendered to next year
        -COALESCE(SUM(amount_gbp) FILTER (WHERE record_type = 'carry_forward_taken'), 0)
            AS carry_forward_taken_gbp,
        COALESCE(SUM(amount_gbp) FILTER (WHERE record_type = 'carry_forward_in'), 0)
            AS carry_forward_in_gbp
    FROM {{ ref('fct_budget_annual') }}
    WHERE NOT is_depreciation_ringfence
    GROUP BY
        group_code,
        fy,
        control_budget
),

-- A control total passes only if every published measure for it is within tolerance
benchmark AS (
    SELECT
        group_code,
        fy,
        control_budget,
        BOOL_AND(is_within_tolerance) AS is_within_tolerance
    FROM {{ ref('mart_budget_benchmark') }}
    GROUP BY
        group_code,
        fy,
        control_budget
),

joined AS (
    SELECT
        budget.group_code,
        budget.fy,
        budget.control_budget,
        included.group_name,
        included.bx_validation_group,
        included.is_included,
        included.is_named_10,
        CASE
            WHEN benchmark.is_within_tolerance THEN 'within'
            WHEN NOT benchmark.is_within_tolerance THEN 'outside'
            ELSE 'not_checked'
        END AS plan_check,
        budget.plan_gbp,
        budget.outturn_gbp,
        budget.carry_forward_taken_gbp,
        budget.carry_forward_in_gbp,
        rates.rate AS carry_forward_rate
    FROM budget
    LEFT JOIN {{ ref('included_groups') }} AS included
        ON budget.group_code = included.group_code
        AND budget.fy = included.fy
    LEFT JOIN benchmark
        ON budget.group_code = benchmark.group_code
        AND budget.fy = benchmark.fy
        AND budget.control_budget = benchmark.control_budget
    LEFT JOIN {{ ref('budget_exchange_rates') }} AS rates
        ON budget.fy = rates.fy
        AND included.bx_validation_group = rates.bx_validation_group
        AND budget.control_budget = rates.control_budget
),

measured AS (
    SELECT
        group_code,
        fy,
        control_budget,
        group_name,
        bx_validation_group,
        is_included,
        is_named_10,
        plan_check,
        plan_gbp,
        outturn_gbp,
        carry_forward_rate,
        plan_check <> 'outside' AND plan_gbp > 0 AS is_measured,
        CASE WHEN plan_check <> 'outside' THEN plan_gbp - outturn_gbp END AS underspend_gbp,
        CASE WHEN plan_check <> 'outside' THEN carry_forward_taken_gbp END AS carry_forward_taken_gbp,
        CASE WHEN plan_check <> 'outside' THEN carry_forward_in_gbp END AS carry_forward_in_gbp
    FROM joined
)

SELECT
    group_code,
    fy,
    control_budget,
    group_name,
    bx_validation_group,
    is_included,
    is_named_10,
    fy IN ('2020-21', '2021-22') AS is_covid_regime,
    plan_check,
    plan_gbp,
    outturn_gbp,
    underspend_gbp,
    CASE WHEN is_measured THEN plan_gbp END AS positive_plan_gbp,
    CASE WHEN is_measured THEN underspend_gbp / plan_gbp END AS underspend_share,
    carry_forward_taken_gbp,
    carry_forward_in_gbp,
    carry_forward_taken_gbp - carry_forward_in_gbp AS net_carry_forward_gbp,
    underspend_gbp + carry_forward_taken_gbp AS underspend_before_carry_forward_gbp,
    carry_forward_rate,
    CASE WHEN is_measured THEN carry_forward_rate * plan_gbp END AS carry_forward_limit_gbp,
    CASE
        WHEN is_measured AND carry_forward_rate > 0
            THEN (carry_forward_taken_gbp - carry_forward_in_gbp) / (carry_forward_rate * plan_gbp)
    END AS limit_used_share
FROM measured
