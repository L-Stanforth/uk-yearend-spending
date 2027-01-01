-- Supplier concentration (doc 03 K21, ADR 0031): the HHI of private and third sector £25k cash
-- over normalised suppliers, per department (and all named departments together) and FY. March is
-- compared with the mean of the eleven April to February monthly HHIs, one month against one month:
-- an HHI over eleven months pooled has more suppliers in it and comes out lower for that reason
-- alone, so it's kept beside the mean only to show the difference. A supplier whose credits exceed
-- its payments counts as zero. Lines with no supplier name are left out. Needs a complete year of
-- files (K23 = 1); "all" pools the departments that have one. K25 is alongside, as doc 03 asks.
WITH complete AS (
    SELECT
        group_code,
        fy,
        spend_value_gbp,
        classified_value_gbp
    FROM {{ ref('mart_data_quality') }}
    WHERE k23_coverage = 1
        AND fy BETWEEN '2016-17' AND '2025-26'
),

lines AS (
    SELECT
        private_line.group_code,
        private_line.fy,
        private_line.fiscal_month,
        private_line.supplier_norm,
        private_line.amount_gbp
    FROM {{ ref('int_private_spend_line') }} AS private_line
    INNER JOIN complete
        ON private_line.group_code = complete.group_code
        AND private_line.fy = complete.fy
    WHERE private_line.supplier_norm <> ''
),

scoped AS (
    SELECT
        group_code AS scope,
        fy,
        fiscal_month,
        supplier_norm,
        amount_gbp
    FROM lines
    UNION ALL
    SELECT
        'all' AS scope,
        fy,
        fiscal_month,
        supplier_norm,
        amount_gbp
    FROM lines
),

-- one row per supplier in each month, and in the eleven months pooled (fiscal_month 0)
supplier_totals AS (
    SELECT
        scope,
        fy,
        fiscal_month,
        supplier_norm,
        GREATEST(SUM(amount_gbp), 0) AS supplier_gbp
    FROM scoped
    GROUP BY
        scope,
        fy,
        fiscal_month,
        supplier_norm
    UNION ALL
    SELECT
        scope,
        fy,
        0 AS fiscal_month,
        supplier_norm,
        GREATEST(SUM(amount_gbp), 0) AS supplier_gbp
    FROM scoped
    WHERE fiscal_month BETWEEN 1 AND 11
    GROUP BY
        scope,
        fy,
        supplier_norm
),

hhi AS (
    SELECT
        scope,
        fy,
        fiscal_month,
        COUNT(*) FILTER (WHERE supplier_gbp > 0) AS suppliers,
        CASE
            WHEN SUM(supplier_gbp) > 0
                THEN SUM(supplier_gbp * supplier_gbp) / (SUM(supplier_gbp) * SUM(supplier_gbp)) * 10000
        END AS hhi
    FROM supplier_totals
    GROUP BY
        scope,
        fy,
        fiscal_month
),

coverage AS (
    SELECT
        group_code AS scope,
        fy,
        1 AS departments,
        spend_value_gbp,
        classified_value_gbp
    FROM complete
    UNION ALL
    SELECT
        'all' AS scope,
        fy,
        COUNT(*) AS departments,
        SUM(spend_value_gbp) AS spend_value_gbp,
        SUM(classified_value_gbp) AS classified_value_gbp
    FROM complete
    GROUP BY fy
)

SELECT
    coverage.scope,
    coverage.fy,
    coverage.departments,
    {{ is_covid_regime('coverage.fy') }} AS is_covid_regime,
    MAX(hhi.hhi) FILTER (WHERE hhi.fiscal_month = 12) AS hhi_march,
    -- K21: null unless all eleven months have an HHI
    CASE
        WHEN COUNT(hhi.hhi) FILTER (WHERE hhi.fiscal_month BETWEEN 1 AND 11) = 11
            THEN AVG(hhi.hhi) FILTER (WHERE hhi.fiscal_month BETWEEN 1 AND 11)
    END AS hhi_apr_feb_mean,
    CASE
        WHEN COUNT(hhi.hhi) FILTER (WHERE hhi.fiscal_month BETWEEN 1 AND 11) = 11
            THEN MAX(hhi.hhi) FILTER (WHERE hhi.fiscal_month = 12)
                - AVG(hhi.hhi) FILTER (WHERE hhi.fiscal_month BETWEEN 1 AND 11)
    END AS k21_delta_hhi,
    MAX(hhi.hhi) FILTER (WHERE hhi.fiscal_month = 0) AS hhi_apr_feb_pooled,
    MAX(hhi.suppliers) FILTER (WHERE hhi.fiscal_month = 12) AS suppliers_march,
    AVG(hhi.suppliers) FILTER (WHERE hhi.fiscal_month BETWEEN 1 AND 11) AS suppliers_apr_feb_mean,
    coverage.classified_value_gbp / NULLIF(coverage.spend_value_gbp, 0) AS k25_classified_share
FROM coverage
LEFT JOIN hhi
    ON coverage.scope = hhi.scope
    AND coverage.fy = hhi.fy
GROUP BY
    coverage.scope,
    coverage.fy,
    coverage.departments,
    coverage.spend_value_gbp,
    coverage.classified_value_gbp
