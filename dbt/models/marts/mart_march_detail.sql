-- What gets bought in March (doc 03 K20, K22; ADR 0031): private and third sector £25k cash per
-- department, K20 category and FY, FY 2016-17 to 2025-26. K20 is K07's index on one category:
-- March over the April to February mean, null when either is <= 0. Contribution is the category's
-- March excess over the department's, null when the department has no March excess to share out.
-- Both need a complete year of files (K23 = 1). K22 counts lines of £1m or more, March and the
-- eleven months before it. Signed sums, so credit notes net off.
WITH category_year AS (
    SELECT
        group_code,
        fy,
        category,
        SUM(amount_gbp) FILTER (WHERE fiscal_month = 12) AS march_gbp,
        SUM(amount_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 11) AS apr_feb_gbp,
        COUNT(*) FILTER (WHERE fiscal_month = 12 AND amount_gbp >= 1000000) AS large_payments_march,
        COUNT(*) FILTER (WHERE fiscal_month BETWEEN 1 AND 11 AND amount_gbp >= 1000000)
            AS large_payments_apr_feb
    FROM {{ ref('int_private_spend_line') }}
    WHERE fy BETWEEN '2016-17' AND '2025-26'
    GROUP BY
        group_code,
        fy,
        category
),

measured AS (
    SELECT
        category_year.group_code,
        category_year.fy,
        category_year.category,
        COALESCE(quality.k23_coverage = 1, FALSE) AS is_complete_year,
        COALESCE(category_year.march_gbp, 0) AS march_gbp,
        COALESCE(category_year.apr_feb_gbp, 0) AS apr_feb_gbp,
        CASE WHEN quality.k23_coverage = 1 THEN COALESCE(category_year.apr_feb_gbp, 0) / 11 END
            AS run_rate_gbp,
        category_year.large_payments_march,
        category_year.large_payments_apr_feb
    FROM category_year
    LEFT JOIN {{ ref('mart_data_quality') }} AS quality
        ON category_year.group_code = quality.group_code
        AND category_year.fy = quality.fy
),

excess AS (
    SELECT
        *,
        march_gbp - run_rate_gbp AS march_excess_gbp,
        SUM(march_gbp - run_rate_gbp) OVER (PARTITION BY group_code, fy) AS department_march_excess_gbp
    FROM measured
)

SELECT
    excess.group_code,
    excess.fy,
    excess.category,
    categories.display_order,
    excess.is_complete_year,
    {{ is_covid_regime('excess.fy') }} AS is_covid_regime,
    excess.march_gbp,
    excess.apr_feb_gbp,
    excess.run_rate_gbp,
    -- K20
    CASE
        WHEN excess.run_rate_gbp > 0 AND excess.march_gbp > 0
            THEN excess.march_gbp / excess.run_rate_gbp
    END AS k20_march_index,
    excess.march_excess_gbp,
    excess.department_march_excess_gbp,
    CASE
        WHEN excess.department_march_excess_gbp > 0
            THEN excess.march_excess_gbp / excess.department_march_excess_gbp
    END AS k20_contribution,
    -- K22
    excess.large_payments_march,
    excess.large_payments_apr_feb
FROM excess
LEFT JOIN {{ ref('dim_expense_category') }} AS categories
    ON excess.category = categories.category
