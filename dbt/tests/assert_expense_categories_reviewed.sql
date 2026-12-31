-- K20 categories (ADR 0031): lists every named department whose reviewed expense types
-- (map_expense_type) cover less than 95% of its private and third sector £25k value, counted
-- either way, FY 2016-17 to 2025-26. A new release can bring in types that need review.
SELECT
    group_code,
    SUM(ABS(amount_gbp)) FILTER (WHERE category_source = 'reviewed') / SUM(ABS(amount_gbp)) AS reviewed_share
FROM {{ ref('int_private_spend_line') }}
WHERE fy BETWEEN '2016-17' AND '2025-26'
GROUP BY group_code
HAVING SUM(ABS(amount_gbp)) FILTER (WHERE category_source = 'reviewed') / SUM(ABS(amount_gbp)) < 0.95
