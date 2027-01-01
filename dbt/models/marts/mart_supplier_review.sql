-- K26 top-supplier review (doc 03 section 4) per named department: of its 50 largest normalised
-- suppliers by value either way, FY 2016-17 to 2025-26, how many have a reviewed sector in
-- supplier_sector_review. Its own mart: the review covers the whole period, not one FY.
WITH supplier_value AS (
    SELECT
        group_code,
        supplier_norm,
        SUM(ABS(amount_gbp)) AS value_gbp
    FROM {{ ref('int_spend_line_sector') }}
    WHERE fy BETWEEN '2016-17' AND '2025-26' AND supplier_norm <> ''
    GROUP BY group_code, supplier_norm
),

top_suppliers AS (
    SELECT
        group_code,
        supplier_norm,
        value_gbp
    FROM supplier_value
    QUALIFY ROW_NUMBER() OVER (PARTITION BY group_code ORDER BY value_gbp DESC, supplier_norm ASC) <= 50
)

SELECT
    group_code,
    COUNT(*) AS suppliers_top,
    -- A reviewed supplier the ONS reclassified has a row per sector, so this isn't a join
    COUNT(*) FILTER (
        WHERE supplier_norm IN (
            SELECT review.supplier_norm FROM {{ ref('supplier_sector_review') }} AS review
        )
    )
        AS suppliers_reviewed,
    suppliers_reviewed / suppliers_top AS k26_reviewed_share,
    SUM(value_gbp) AS value_top_gbp
FROM top_suppliers
GROUP BY group_code
