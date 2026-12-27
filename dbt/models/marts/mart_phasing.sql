-- Phasing metrics (doc 03 Q1 and Q1b) per departmental group, control budget, cost type and
-- FY. Every ratio keeps its numerator and denominator, so BI tools recompute ratios of sums
-- (ADR 0004).
{% set month_columns = ['apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec', 'jan', 'feb', 'mar'] %}

WITH by_cost_type AS (
    -- Pay and non-pay rows exist for the RDEL slice only (doc 03 Q1b)
    SELECT
        group_code,
        fy,
        control_budget,
        cost_type,
        fiscal_month,
        amount_final_gbp,
        amount_first_reported_gbp
    FROM {{ ref('int_oscar_month_outturn') }}
    WHERE control_budget = 'RDEL'

    UNION ALL

    SELECT
        group_code,
        fy,
        control_budget,
        'all' AS cost_type,
        fiscal_month,
        SUM(amount_final_gbp) AS amount_final_gbp,
        SUM(amount_first_reported_gbp) AS amount_first_reported_gbp
    FROM {{ ref('int_oscar_month_outturn') }}
    GROUP BY
        group_code,
        fy,
        control_budget,
        fiscal_month
),

period_0_years AS (
    -- Only OSCAR I final returns carry a Period 0; the in-year files have none (doc 03)
    SELECT DISTINCT fy
    FROM {{ ref('int_oscar_month_outturn') }}
    WHERE fiscal_month = 0
),

slice_years AS (
    SELECT
        group_code,
        fy,
        control_budget,
        cost_type,
        {% for month in month_columns %}
            MAX(amount_final_gbp) FILTER (WHERE fiscal_month = {{ loop.index }}) AS {{ month }}_gbp,
        {% endfor %}
        -- K02: null if any month from April to February is missing
        CASE
            WHEN COUNT(amount_final_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 11) = 11
                THEN AVG(amount_final_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 11)
        END AS run_rate_gbp,
        CASE
            WHEN COUNT(amount_final_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 11) = 11
                THEN MEDIAN(amount_final_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 11)
        END AS run_rate_median_gbp,
        CASE
            WHEN COUNT(amount_final_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 12) = 12
                THEN SUM(amount_final_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 12)
        END AS apr_to_mar_gbp,
        -- K37: a group that filed its final months without a Period 0 has a Period 0 of zero,
        -- in a year whose final returns have Period 0 rows at all; otherwise K37 is null
        CASE
            WHEN COUNT(amount_final_gbp) > 0 AND fy IN (SELECT period_0_years.fy FROM period_0_years)
                THEN COALESCE(MAX(amount_final_gbp) FILTER (WHERE fiscal_month = 0), 0)
        END AS period_0_gbp,
        MAX(amount_first_reported_gbp) FILTER (WHERE fiscal_month = 12) AS mar_first_reported_gbp,
        CASE
            WHEN COUNT(amount_first_reported_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 11) = 11
                THEN AVG(amount_first_reported_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 11)
        END AS run_rate_first_reported_gbp
    FROM by_cost_type
    GROUP BY
        group_code,
        fy,
        control_budget,
        cost_type
),

index_floors AS (
    SELECT
        group_code,
        fy,
        control_budget,
        cost_type,
        {% for month in month_columns %}
            {{ month }}_gbp,
        {% endfor %}
        run_rate_gbp,
        run_rate_median_gbp,
        apr_to_mar_gbp,
        period_0_gbp,
        mar_first_reported_gbp,
        run_rate_first_reported_gbp,
        -- K31 / K31b and K32 / K32b: the pay or non-pay run rate must reach the larger of £2m a
        -- month and 5% of the group's RDEL run rate (ADR 0006 section 1, ADR 0012), judged
        -- within each variant
        GREATEST(
            2000000,
            0.05 * MAX(CASE WHEN cost_type = 'all' THEN run_rate_gbp END) OVER group_year
        ) AS index_floor_gbp,
        GREATEST(
            2000000,
            0.05 * MAX(CASE WHEN cost_type = 'all' THEN run_rate_first_reported_gbp END) OVER group_year
        ) AS index_floor_first_reported_gbp
    FROM slice_years
    WINDOW group_year AS (PARTITION BY group_code, fy, control_budget)
),

march_indices AS (
    SELECT
        group_code,
        fy,
        control_budget,
        cost_type,
        {% for month in month_columns %}
            {{ month }}_gbp,
        {% endfor %}
        run_rate_gbp,
        run_rate_median_gbp,
        apr_to_mar_gbp,
        period_0_gbp,
        mar_first_reported_gbp,
        run_rate_first_reported_gbp,
        -- K03 (K31 on pay rows, K32 on non-pay rows): null when R <= 0 or March <= 0 (V10)
        CASE
            WHEN run_rate_gbp > 0
                AND mar_gbp > 0
                AND (cost_type = 'all' OR run_rate_gbp >= index_floor_gbp)
                THEN mar_gbp / run_rate_gbp
        END AS march_index,
        -- K03b (K31b, K32b): the same from first-reported values
        CASE
            WHEN run_rate_first_reported_gbp > 0
                AND mar_first_reported_gbp > 0
                AND (cost_type = 'all' OR run_rate_first_reported_gbp >= index_floor_first_reported_gbp)
                THEN mar_first_reported_gbp / run_rate_first_reported_gbp
        END AS march_index_first_reported
    FROM index_floors
),

arrears AS (
    SELECT
        group_code,
        fy,
        BOOL_OR(is_arrears) AS is_arrears
    FROM {{ ref('int_oscar_return_dept') }}
    GROUP BY
        group_code,
        fy
),

-- K18 compares two returns of the forecast mart: R13's months 1 to 12 against the December
-- forecast (r_SE), each under its null rules. Only returns, never the annual outturn files (V7).
late_spend_up AS (
    SELECT
        group_code,
        fy,
        control_budget,
        forecast_gbp AS forecast_at_r_se_gbp,
        actual_gbp AS final_forecast_gbp,
        COALESCE(forecast_gbp > 0 AND actual_gbp IS NOT NULL, FALSE) AS is_defined
    FROM {{ ref('mart_forecast_accuracy') }}
    WHERE is_r_se
)

SELECT
    indices.group_code,
    indices.fy,
    indices.control_budget,
    indices.cost_type,
    included.is_included,
    included.is_named_10,
    indices.fy IN ('2020-21', '2021-22') AS is_covid_regime,
    arrears.is_arrears,
    {% for month in month_columns %}
        indices.{{ month }}_gbp,
    {% endfor %}
    indices.run_rate_gbp,
    indices.run_rate_median_gbp,
    indices.march_index,
    indices.mar_first_reported_gbp,
    indices.run_rate_first_reported_gbp,
    indices.march_index_first_reported,
    -- K04
    indices.mar_gbp - indices.run_rate_gbp AS march_excess_gbp,
    -- K05: null when March or the year is <= 0, the ratio rule in doc 04 section 7
    indices.apr_to_mar_gbp,
    CASE
        WHEN indices.mar_gbp > 0 AND indices.apr_to_mar_gbp > 0
            THEN indices.mar_gbp / indices.apr_to_mar_gbp
    END AS march_share,
    -- K06: the denominator is |S(12)|, so a net-credit March keeps the sign of the revision
    indices.mar_gbp - indices.mar_first_reported_gbp AS march_revision_gbp,
    ABS(indices.mar_gbp) AS abs_mar_gbp,
    (
        (indices.mar_gbp - indices.mar_first_reported_gbp)
        / NULLIF(ABS(indices.mar_gbp), 0)
    ) AS march_revision_share,
    -- K33 / K33b: K32 - K31, held on the RDEL all row because it compares two rows
    CASE
        WHEN indices.control_budget = 'RDEL' AND indices.cost_type = 'all'
            THEN MAX(CASE WHEN indices.cost_type = 'non-pay' THEN indices.march_index END) OVER group_year
                - MAX(CASE WHEN indices.cost_type = 'pay' THEN indices.march_index END) OVER group_year
    END AS non_pay_specific_march_excess,
    CASE
        WHEN indices.control_budget = 'RDEL' AND indices.cost_type = 'all'
            THEN MAX(CASE WHEN indices.cost_type = 'non-pay' THEN indices.march_index_first_reported END)
                    OVER group_year
                - MAX(CASE WHEN indices.cost_type = 'pay' THEN indices.march_index_first_reported END)
                    OVER group_year
    END AS non_pay_specific_march_excess_first_reported,
    -- K37: null when the denominator is <= 0, the same ratio rule
    indices.period_0_gbp,
    indices.apr_to_mar_gbp + indices.period_0_gbp AS apr_to_mar_and_period_0_gbp,
    CASE
        WHEN indices.apr_to_mar_gbp + indices.period_0_gbp > 0
            THEN indices.period_0_gbp / (indices.apr_to_mar_gbp + indices.period_0_gbp)
    END AS period_0_share,
    -- K18 on the all rows: (F(final) - F(r_SE)) / F(r_SE), null when F(r_SE) <= 0
    CASE
        WHEN indices.cost_type = 'all' AND late.is_defined
            THEN late.forecast_at_r_se_gbp
    END AS forecast_at_r_se_gbp,
    CASE
        WHEN indices.cost_type = 'all' AND late.is_defined
            THEN late.final_forecast_gbp - late.forecast_at_r_se_gbp
    END AS late_spend_up_gbp,
    CASE
        WHEN indices.cost_type = 'all' AND late.is_defined
            THEN (late.final_forecast_gbp - late.forecast_at_r_se_gbp) / late.forecast_at_r_se_gbp
    END AS late_spend_up_share
FROM march_indices AS indices
LEFT JOIN {{ ref('included_groups') }} AS included
    ON indices.fy = included.fy
    AND indices.group_code = included.group_code
LEFT JOIN arrears
    ON indices.fy = arrears.fy
    AND indices.group_code = arrears.group_code
LEFT JOIN late_spend_up AS late
    ON indices.group_code = late.group_code
    AND indices.fy = late.fy
    AND indices.control_budget = late.control_budget
WINDOW group_year AS (PARTITION BY indices.group_code, indices.fy, indices.control_budget)
