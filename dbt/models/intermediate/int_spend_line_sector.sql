-- One row per £25k spend line (line_status = 'line') with its normalised supplier and its K19
-- recipient sector on the payment date (the file's first month when undated), so a body the ONS
-- reclassified counts in the right sector on each side of the date. Never published.
SELECT
    spend_line.file_id,
    spend_line.row_number,
    spend_line.group_code,
    spend_line.organisation_code,
    spend_line.expense_type,
    spend_line.fy,
    spend_line.spend_month,
    spend_line.amount_gbp,
    spelling.supplier_norm,
    sector.recipient_sector,
    sector.sector_source
FROM {{ ref('int_spend_line') }} AS spend_line
INNER JOIN {{ ref('int_supplier_match') }} AS spelling
    ON COALESCE(spend_line.supplier, '') = spelling.supplier
INNER JOIN {{ ref('int_recipient_sector') }} AS sector
    ON
    spelling.supplier_norm = sector.supplier_norm
    AND COALESCE(spend_line.payment_date, spend_line.period_start)
    BETWEEN sector.valid_from AND sector.valid_to
WHERE spend_line.line_status = 'line'
