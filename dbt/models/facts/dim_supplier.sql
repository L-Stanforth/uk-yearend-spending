-- One row per normalised £25k supplier: its most common published spelling and its latest K19
-- recipient sector. Never published (ADR 0007). is_individual_suspected comes with D1 (ADR 0029).
WITH spellings AS (
    SELECT
        spelling.supplier_norm,
        MODE(spelling.supplier ORDER BY spelling.supplier) AS display_name
    FROM {{ ref('int_spend_line') }} AS spend_line
    INNER JOIN {{ ref('int_supplier_match') }} AS spelling
        ON COALESCE(spend_line.supplier, '') = spelling.supplier
    WHERE spend_line.line_status = 'line'
    GROUP BY spelling.supplier_norm
)

SELECT
    spellings.supplier_norm,
    spellings.display_name,
    sector.recipient_sector,
    sector.sector_source
FROM spellings
INNER JOIN {{ ref('int_recipient_sector') }} AS sector
    ON spellings.supplier_norm = sector.supplier_norm
QUALIFY ROW_NUMBER() OVER (PARTITION BY spellings.supplier_norm ORDER BY sector.valid_from DESC) = 1
