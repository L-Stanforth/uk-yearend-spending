-- The K36 wording rule (doc 03 Q1b, ADR 0006 section 4), run once in stage 2. The finding may call
-- a non-pay-specific March excess "behaviour" only if, in plan years 2016-17 to 2019-20,
-- department-years with K17 at r_SE above K12 show a pooled first-reported excess at least 0.10
-- higher than those at or below it, with at least 8 department-years in each group. The excess is
-- pooled as the spike test pools it: summed non-pay March over summed non-pay run rate, less the
-- same for pay. The COVID years 2020-21 and 2021-22 are a sensitivity only. The thresholds are fixed
-- by ADR 0006 and don't change after results.
WITH variants (variant, last_fy, includes_covid_regime) AS (
    VALUES
        ('headline', '2019-20', FALSE),
        ('with_covid_years', '2021-22', TRUE)
),

population AS (
    SELECT
        variants.variant,
        department_year.group_code,
        department_year.fy,
        department_year.is_above_limit,
        department_year.pay_mar_gbp,
        department_year.pay_run_rate_gbp,
        department_year.non_pay_mar_gbp,
        department_year.non_pay_run_rate_gbp
    FROM {{ ref('int_wording_rule_department_year') }} AS department_year
    CROSS JOIN variants
    -- A department-year with no K17 or K12 comparison has a null is_above_limit, so no count takes it
    WHERE department_year.fy <= variants.last_fy
        AND (
            department_year.is_in_gate
            -- A COVID year leaves the gate before its other checks, so the sensitivity applies them
            OR (
                variants.includes_covid_regime
                AND department_year.gate_exclusion_reason = 'COVID regime'
                AND NOT department_year.is_arrears
                AND department_year.pay_march_index IS NOT NULL
                AND department_year.non_pay_march_index IS NOT NULL
            )
        )
),

pooled AS (
    -- From variants, so each variant has a row (insufficient data) even with no department-years
    SELECT
        variants.variant,
        COUNT(population.group_code) FILTER (WHERE population.is_above_limit) AS above_count,
        COUNT(population.group_code) FILTER (WHERE NOT population.is_above_limit) AS at_or_below_count,
        SUM(population.non_pay_mar_gbp) FILTER (WHERE population.is_above_limit) AS above_non_pay_mar_gbp,
        SUM(population.non_pay_run_rate_gbp) FILTER (WHERE population.is_above_limit)
            AS above_non_pay_run_rate_gbp,
        SUM(population.pay_mar_gbp) FILTER (WHERE population.is_above_limit) AS above_pay_mar_gbp,
        SUM(population.pay_run_rate_gbp) FILTER (WHERE population.is_above_limit) AS above_pay_run_rate_gbp,
        SUM(population.non_pay_mar_gbp) FILTER (WHERE NOT population.is_above_limit) AS below_non_pay_mar_gbp,
        SUM(population.non_pay_run_rate_gbp) FILTER (WHERE NOT population.is_above_limit)
            AS below_non_pay_run_rate_gbp,
        SUM(population.pay_mar_gbp) FILTER (WHERE NOT population.is_above_limit) AS below_pay_mar_gbp,
        SUM(population.pay_run_rate_gbp) FILTER (WHERE NOT population.is_above_limit)
            AS below_pay_run_rate_gbp
    FROM variants
    LEFT JOIN population
        ON variants.variant = population.variant
    GROUP BY variants.variant
),

excesses AS (
    SELECT
        variant,
        above_count,
        at_or_below_count,
        above_non_pay_mar_gbp,
        above_non_pay_run_rate_gbp,
        above_pay_mar_gbp,
        above_pay_run_rate_gbp,
        below_non_pay_mar_gbp,
        below_non_pay_run_rate_gbp,
        below_pay_mar_gbp,
        below_pay_run_rate_gbp,
        above_non_pay_mar_gbp / NULLIF(above_non_pay_run_rate_gbp, 0)
        - above_pay_mar_gbp / NULLIF(above_pay_run_rate_gbp, 0) AS above_excess,
        below_non_pay_mar_gbp / NULLIF(below_non_pay_run_rate_gbp, 0)
        - below_pay_mar_gbp / NULLIF(below_pay_run_rate_gbp, 0) AS below_excess
    FROM pooled
)

SELECT
    variant,
    above_count,
    at_or_below_count,
    above_non_pay_mar_gbp,
    above_non_pay_run_rate_gbp,
    above_pay_mar_gbp,
    above_pay_run_rate_gbp,
    below_non_pay_mar_gbp,
    below_non_pay_run_rate_gbp,
    below_pay_mar_gbp,
    below_pay_run_rate_gbp,
    above_excess,
    below_excess,
    above_excess - below_excess AS excess_gap,
    COALESCE(above_count >= 8 AND at_or_below_count >= 8 AND above_excess - below_excess >= 0.10, FALSE)
        AS is_behaviour_wording_allowed,
    CASE
        WHEN above_count < 8 OR at_or_below_count < 8 THEN 'insufficient data'
        WHEN above_excess - below_excess >= 0.10 THEN 'behaviour'
        ELSE 'not linked to the carry-forward position'
    END AS wording
FROM excesses
