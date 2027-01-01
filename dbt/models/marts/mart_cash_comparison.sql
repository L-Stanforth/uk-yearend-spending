-- Cash vs accruals per OSCAR group and FY (doc 03 K07, K08, K28, K30; ADR 0030). K28 is matched
-- cash over comparable accruals, and it is the gate: the cash and accruals indices are shown only
-- where 0.5 <= K28 <= 2.0, since cash far above accruals is as much a scope mismatch as cash far
-- below. The band was fixed before any index was compared. Each index follows K03's null rule (null
-- when the run rate or the month is <= 0) and needs all its months: twelve months of cash for K07,
-- April of the next FY for K08, twelve reported months of accruals for K30. Numerators and
-- denominators are kept on every row, so the gate can be read off them.
WITH cash_year AS (
    SELECT
        group_code,
        fy,
        COUNT(*) AS cash_months,
        SUM(cash_gbp) AS cash_fy_gbp,
        SUM(cash_gbp) FILTER (WHERE fiscal_month = 12) AS cash_march_gbp,
        CASE
            WHEN COUNT(*) FILTER (WHERE fiscal_month BETWEEN 1 AND 11) = 11
                THEN AVG(cash_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 11)
        END AS cash_run_rate_gbp
    FROM {{ ref('int_cash_month') }}
    GROUP BY
        group_code,
        fy
),

cash_april AS (
    SELECT
        group_code,
        fy,
        cash_gbp
    FROM {{ ref('int_cash_month') }}
    WHERE fiscal_month = 1
),

accruals_year AS (
    SELECT
        group_code,
        fy,
        COUNT(*) AS accruals_months,
        SUM(comparable_gbp) AS accruals_fy_gbp,
        SUM(comparable_gbp) FILTER (WHERE fiscal_month = 12) AS accruals_march_gbp,
        AVG(comparable_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 11) AS accruals_run_rate_gbp,
        SUM(utilisation_gbp) AS utilisation_fy_gbp,
        SUM(utilisation_gbp) FILTER (WHERE fiscal_month = 12) AS utilisation_march_gbp,
        AVG(utilisation_gbp) FILTER (WHERE fiscal_month BETWEEN 1 AND 11) AS utilisation_run_rate_gbp
    FROM {{ ref('int_comparable_accruals_month') }}
    GROUP BY
        group_code,
        fy
),

joined AS (
    SELECT
        cash_year.group_code,
        cash_year.fy,
        cash_year.cash_months,
        COALESCE(accruals_year.accruals_months, 0) AS accruals_months,
        cash_year.cash_fy_gbp,
        cash_year.cash_march_gbp,
        cash_year.cash_run_rate_gbp,
        cash_april.cash_gbp AS cash_april_next_gbp,
        accruals_year.accruals_fy_gbp,
        accruals_year.accruals_march_gbp,
        accruals_year.accruals_run_rate_gbp,
        accruals_year.utilisation_fy_gbp,
        accruals_year.accruals_fy_gbp + accruals_year.utilisation_fy_gbp AS accruals_with_utilisation_fy_gbp,
        accruals_year.accruals_march_gbp + accruals_year.utilisation_march_gbp
            AS accruals_with_utilisation_march_gbp,
        accruals_year.accruals_run_rate_gbp + accruals_year.utilisation_run_rate_gbp
            AS accruals_with_utilisation_run_rate_gbp
    FROM cash_year
    LEFT JOIN accruals_year
        ON cash_year.group_code = accruals_year.group_code
        AND cash_year.fy = accruals_year.fy
    -- K08: April of the next FY
    LEFT JOIN cash_april
        ON cash_year.group_code = cash_april.group_code
        AND cash_april.fy = PRINTF(
            '%d-%02d',
            CAST(LEFT(cash_year.fy, 4) AS INTEGER) + 1,
            (CAST(LEFT(cash_year.fy, 4) AS INTEGER) + 2) % 100
        )
    WHERE cash_year.fy BETWEEN '2016-17' AND '2025-26'
),

coverage AS (
    SELECT
        *,
        -- K28: null without twelve months on both sides or a positive accruals total
        CASE
            WHEN cash_months = 12 AND accruals_months = 12 AND accruals_fy_gbp > 0
                THEN cash_fy_gbp / accruals_fy_gbp
        END AS k28_coverage,
        CASE
            WHEN cash_months = 12 AND accruals_months = 12 AND accruals_march_gbp > 0
                THEN cash_march_gbp / accruals_march_gbp
        END AS k28_march_coverage,
        CASE
            WHEN cash_months = 12 AND accruals_months = 12 AND accruals_with_utilisation_fy_gbp > 0
                THEN cash_fy_gbp / accruals_with_utilisation_fy_gbp
        END AS k28_coverage_with_utilisation
    FROM joined
),

gated AS (
    SELECT
        *,
        CASE
            WHEN accruals_months = 0 THEN 'no accruals'
            WHEN cash_months < 12 OR accruals_months < 12 THEN 'incomplete months'
            WHEN k28_coverage IS NULL THEN 'no positive accruals'
            WHEN k28_coverage < 0.5 THEN 'cash below half of accruals'
            WHEN k28_coverage > 2.0 THEN 'cash above twice accruals'
            ELSE 'comparable'
        END AS coverage_status
    FROM coverage
)

SELECT
    gated.group_code,
    gated.fy,
    -- By group alone: 2023-24 has no OSCAR, so included_groups has no rows for it
    gated.group_code IN (
        SELECT included.group_code
        FROM {{ ref('included_groups') }} AS included
        WHERE included.is_named_10
    ) AS is_named_10,
    {{ is_covid_regime('gated.fy') }} AS is_covid_regime,
    date_basis.date_basis,
    gated.cash_months,
    gated.accruals_months,
    gated.cash_fy_gbp,
    gated.accruals_fy_gbp,
    gated.k28_coverage,
    gated.cash_march_gbp,
    gated.accruals_march_gbp,
    gated.k28_march_coverage,
    gated.coverage_status,
    gated.coverage_status = 'comparable' AS is_comparable,
    gated.cash_run_rate_gbp,
    -- K07
    CASE
        WHEN gated.coverage_status = 'comparable'
            AND gated.cash_run_rate_gbp > 0
            AND gated.cash_march_gbp > 0
            THEN gated.cash_march_gbp / gated.cash_run_rate_gbp
    END AS k07_cash_march_index,
    gated.cash_april_next_gbp,
    -- K08
    CASE
        WHEN gated.coverage_status = 'comparable'
            AND gated.cash_run_rate_gbp > 0
            AND gated.cash_april_next_gbp > 0
            THEN gated.cash_april_next_gbp / gated.cash_run_rate_gbp
    END AS k08_cash_april_index,
    gated.accruals_run_rate_gbp,
    -- K30
    CASE
        WHEN gated.coverage_status = 'comparable'
            AND gated.accruals_run_rate_gbp > 0
            AND gated.accruals_march_gbp > 0
            THEN gated.accruals_march_gbp / gated.accruals_run_rate_gbp
    END AS k30_accruals_march_index,
    -- ADR 0009 sensitivity: utilisation of provisions added back to the accruals side. The gate
    -- stays on the headline K28.
    gated.utilisation_fy_gbp,
    gated.accruals_with_utilisation_fy_gbp,
    gated.k28_coverage_with_utilisation,
    gated.accruals_with_utilisation_march_gbp,
    gated.accruals_with_utilisation_run_rate_gbp,
    CASE
        WHEN gated.coverage_status = 'comparable'
            AND gated.accruals_with_utilisation_run_rate_gbp > 0
            AND gated.accruals_with_utilisation_march_gbp > 0
            THEN gated.accruals_with_utilisation_march_gbp / gated.accruals_with_utilisation_run_rate_gbp
    END AS k30_with_utilisation_march_index
FROM gated
LEFT JOIN {{ ref('spend25k_date_basis') }} AS date_basis
    ON gated.group_code = date_basis.group_code
