-- £25k cash by recipient sector (K19) per named department, FY and month, FY 2016-17 to 2025-26:
-- what goes to other public bodies (transfers, never dropped) beside what's bought from the private
-- and third sector. Signed sums; credit notes net off.
SELECT
    group_code,
    fy,
    spend_month,
    recipient_sector,
    recipient_sector NOT IN ('private and third sector', 'unclassified') AS is_public_sector,
    SUM(amount_gbp) AS amount_gbp,
    COUNT(*) AS line_count
FROM {{ ref('int_spend_line_sector') }}
WHERE fy BETWEEN '2016-17' AND '2025-26'
GROUP BY group_code, fy, spend_month, recipient_sector
