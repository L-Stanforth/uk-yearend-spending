-- £25k lines paid to the private and third sector (K19), with their K20 category and fiscal month:
-- the base for K20, K21 and K22 (ADR 0031). Lines with no spend_month (undated, in a file covering
-- several months) are left out.
-- Never published (ADR 0007).
SELECT
    spend_line.file_id,
    spend_line.row_number,
    spend_line.group_code,
    spend_line.fy,
    CAST((MONTH(spend_line.spend_month) + 8) % 12 + 1 AS INTEGER) AS fiscal_month,
    spend_line.amount_gbp,
    sector.supplier_norm,
    category.category,
    category.category_source
FROM {{ ref('int_spend_line') }} AS spend_line
INNER JOIN {{ ref('int_spend_line_sector') }} AS sector
    ON spend_line.file_id = sector.file_id
    AND spend_line.row_number = sector.row_number
INNER JOIN {{ ref('int_expense_category') }} AS category
    ON spend_line.group_code = category.group_code
    AND {{ normalise_expense_type('spend_line.expense_type') }} = category.expense_type_norm
WHERE spend_line.line_status = 'line'
    AND spend_line.spend_month IS NOT NULL
    AND sector.recipient_sector = 'private and third sector'
