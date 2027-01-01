-- Matched-scope £25k cash by OSCAR group, FY and fiscal month, by payment month (doc 03 K07, K08,
-- K28; ADR 0030). A line counts when map_source_org puts its entity in the matched scope and its
-- recipient isn't central government or the NHS: OSCAR drops a department's grants to bodies in its
-- own group and records their spending instead, so that cash has no accruals counterpart. Each
-- matched organisation sits in one OSCAR group in every year, so it takes that group even in a year
-- OSCAR wasn't published (2023-24); DExEU's lines in Cabinet Office files go to DEU077. A month with
-- a known gap counts as missing, so it has no row (spend25k_known_gaps, ADR 0034).
WITH organisation_group AS (
    SELECT DISTINCT
        organisation_code,
        group_code
    FROM {{ ref('int_oscar_status_resolved') }}
)

SELECT
    organisation_group.group_code,
    spend_line.fy,
    -- April is fiscal month 1, March 12
    CAST((MONTH(spend_line.spend_month) + 8) % 12 + 1 AS INTEGER) AS fiscal_month,
    SUM(spend_line.amount_gbp) AS cash_gbp,
    COUNT(*) AS line_count
FROM {{ ref('int_spend_line') }} AS spend_line
INNER JOIN {{ ref('int_spend_line_sector') }} AS sector
    ON spend_line.file_id = sector.file_id
    AND spend_line.row_number = sector.row_number
INNER JOIN organisation_group
    ON spend_line.organisation_code = organisation_group.organisation_code
LEFT JOIN {{ ref('spend25k_known_gaps') }} AS known_gap
    ON organisation_group.group_code = known_gap.group_code
    AND spend_line.spend_month = known_gap.spend_month
WHERE known_gap.group_code IS NULL
    AND spend_line.line_status = 'line'
    AND spend_line.spend_month IS NOT NULL
    AND sector.recipient_sector NOT IN ('central government', 'NHS')
GROUP BY
    organisation_group.group_code,
    spend_line.fy,
    fiscal_month
