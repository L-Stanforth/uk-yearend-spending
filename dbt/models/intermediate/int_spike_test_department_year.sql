-- The spike test's inputs (doc 03 Q1b, ADR 0006 section 4): pay and non-pay on the controllable RDEL
-- slice per test variant, named department and FY, by month, and whether the department-year is in
-- the gate. Each variant changes one thing from the headline. The two exclusion variants drop their
-- department-years here (ADR 0006 section 4, ADR 0012); the others change where the values come from.
{% set month_columns = ['apr', 'may', 'jun', 'jul', 'aug', 'sep', 'oct', 'nov', 'dec', 'jan', 'feb', 'mar'] %}

WITH variants (
    variant, uses_final_return, pay_excludes_esa_p2, keeps_provision_utilisation, excludes_unclassified_income
) AS (
    VALUES
        ('headline', FALSE, FALSE, FALSE, FALSE),
        ('without_dhsc_and_dfe', FALSE, FALSE, FALSE, FALSE),
        ('without_dft_2019_20', FALSE, FALSE, FALSE, FALSE),
        ('final_return', TRUE, FALSE, FALSE, FALSE),
        ('pay_excluding_esa_p2', FALSE, TRUE, FALSE, FALSE),
        ('provision_utilisation_kept_in', FALSE, FALSE, TRUE, FALSE),
        ('unclassified_income_excluded', FALSE, FALSE, FALSE, TRUE)
),

variant_rows AS (
    SELECT
        variants.variant,
        outturn.group_code,
        outturn.fy,
        outturn.fiscal_month,
        outturn.cost_type,
        CASE
            WHEN variants.uses_final_return THEN outturn.amount_final_gbp
            WHEN variants.keeps_provision_utilisation
                THEN outturn.amount_first_reported_gbp + outturn.amount_first_reported_utilisation_gbp
            -- Published RDEL outturn leaves these income rows out (ADR 0015)
            WHEN variants.excludes_unclassified_income
                THEN outturn.amount_first_reported_gbp - outturn.amount_first_reported_unclassified_income_gbp
            ELSE outturn.amount_first_reported_gbp
        END AS amount_gbp,
        -- Bought-in staff move from pay to non-pay, so the RDEL slice is unchanged
        CASE
            WHEN variants.pay_excludes_esa_p2 AND outturn.cost_type = 'pay'
                THEN outturn.amount_first_reported_esa_p2_gbp
            ELSE 0
        END AS esa_p2_moved_gbp,
        outturn.amount_first_reported_gbp IS NOT NULL AS is_first_reported
    FROM {{ ref('int_oscar_month_outturn') }} AS outturn
    INNER JOIN {{ ref('included_groups') }} AS included
        ON outturn.fy = included.fy
        AND outturn.group_code = included.group_code
    CROSS JOIN variants
    WHERE included.is_named_10
        AND outturn.control_budget = 'RDEL'
        AND outturn.fiscal_month BETWEEN 1 AND 12
        AND NOT (variants.variant = 'without_dhsc_and_dfe' AND outturn.group_code IN ('DOH033', 'DFE022'))
        AND NOT (
            variants.variant = 'without_dft_2019_20'
            AND outturn.group_code = 'DFT004'
            AND outturn.fy = '2019-20'
        )
),

months AS (
    SELECT
        variant,
        group_code,
        fy,
        fiscal_month,
        -- A month the return doesn't hold stays null on both sides
        SUM(amount_gbp) FILTER (WHERE cost_type = 'pay') - SUM(esa_p2_moved_gbp) AS pay_gbp,
        SUM(amount_gbp) FILTER (WHERE cost_type = 'non-pay') + SUM(esa_p2_moved_gbp) AS non_pay_gbp,
        BOOL_OR(is_first_reported) AS is_first_reported
    FROM variant_rows
    GROUP BY
        variant,
        group_code,
        fy,
        fiscal_month
),

department_years AS (
    SELECT
        variant,
        group_code,
        fy,
        {% for month in month_columns %}
            MAX(pay_gbp) FILTER (WHERE fiscal_month = {{ loop.index }}) AS pay_{{ month }}_gbp,
        {% endfor %}
        {% for month in month_columns %}
            MAX(non_pay_gbp) FILTER (WHERE fiscal_month = {{ loop.index }}) AS non_pay_{{ month }}_gbp,
        {% endfor %}
        CASE
            WHEN COUNT(pay_gbp) FILTER (WHERE fiscal_month <= 11) = 11
                THEN AVG(pay_gbp) FILTER (WHERE fiscal_month <= 11)
        END AS pay_run_rate_gbp,
        CASE
            WHEN COUNT(non_pay_gbp) FILTER (WHERE fiscal_month <= 11) = 11
                THEN AVG(non_pay_gbp) FILTER (WHERE fiscal_month <= 11)
        END AS non_pay_run_rate_gbp,
        CASE
            WHEN COUNT(pay_gbp + non_pay_gbp) FILTER (WHERE fiscal_month <= 11) = 11
                THEN AVG(pay_gbp + non_pay_gbp) FILTER (WHERE fiscal_month <= 11)
        END AS rdel_run_rate_gbp,
        -- The gate needs a first-reported March whichever return the variant's values come from
        COUNT(*) FILTER (WHERE fiscal_month = 12 AND is_first_reported) > 0 AS has_first_reported_march
    FROM months
    GROUP BY
        variant,
        group_code,
        fy
),

-- K31b and K32b on the variant's values (K31 and K32 for the final-return variant), with the null
-- rules of mart_phasing: run rate or March <= 0, or a run rate below the larger of £2m a month and
-- 5% of the RDEL run rate (ADR 0006 section 1, ADR 0012)
indices AS (
    SELECT
        variant,
        group_code,
        fy,
        has_first_reported_march,
        CASE
            WHEN pay_run_rate_gbp > 0
                AND pay_mar_gbp > 0
                AND pay_run_rate_gbp >= GREATEST(2000000, 0.05 * rdel_run_rate_gbp)
                THEN pay_mar_gbp / pay_run_rate_gbp
        END AS pay_march_index,
        CASE
            WHEN non_pay_run_rate_gbp > 0
                AND non_pay_mar_gbp > 0
                AND non_pay_run_rate_gbp >= GREATEST(2000000, 0.05 * rdel_run_rate_gbp)
                THEN non_pay_mar_gbp / non_pay_run_rate_gbp
        END AS non_pay_march_index
    FROM department_years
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

-- Gate population (ADR 0006 section 4): non-COVID years with a usable first-reported March, minus
-- arrears and null indices. The first reason that applies is kept.
gate AS (
    SELECT
        indices.variant,
        indices.group_code,
        indices.fy,
        indices.pay_march_index,
        indices.non_pay_march_index,
        COALESCE(arrears.is_arrears, FALSE) AS is_arrears,
        CASE
            WHEN {{ is_covid_regime('indices.fy') }} THEN 'COVID regime'
            WHEN arrears.is_arrears THEN 'arrears'
            WHEN NOT indices.has_first_reported_march THEN 'no first-reported March'
            WHEN indices.pay_march_index IS NULL THEN 'pay index null'
            WHEN indices.non_pay_march_index IS NULL THEN 'non-pay index null'
        END AS gate_exclusion_reason
    FROM indices
    LEFT JOIN arrears
        ON indices.group_code = arrears.group_code
        AND indices.fy = arrears.fy
)

SELECT
    department_years.variant,
    department_years.group_code,
    department_years.fy,
    {% for month in month_columns %}
        department_years.pay_{{ month }}_gbp,
    {% endfor %}
    {% for month in month_columns %}
        department_years.non_pay_{{ month }}_gbp,
    {% endfor %}
    department_years.pay_run_rate_gbp,
    department_years.non_pay_run_rate_gbp,
    department_years.rdel_run_rate_gbp,
    gate.pay_march_index,
    gate.non_pay_march_index,
    gate.is_arrears,
    gate.gate_exclusion_reason,
    gate.gate_exclusion_reason IS NULL AS is_in_gate
FROM department_years
INNER JOIN gate
    ON department_years.variant = gate.variant
    AND department_years.group_code = gate.group_code
    AND department_years.fy = gate.fy
