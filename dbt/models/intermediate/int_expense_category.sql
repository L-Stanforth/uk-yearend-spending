-- Each department's £25k expense types with a K20 category (doc 03 K20, ADR 0031). The reviewed
-- map_expense_type seed comes first (each department's types covering 95% of its private-sector
-- value); any other type takes the first expense_category_rules pattern it matches, else unmapped.
-- "non-pfi" and "non it" are rewritten before matching, so the PFI and IT patterns skip them
-- (DuckDB's regular expressions have no lookbehind).
WITH expense_types AS (
    SELECT DISTINCT
        group_code,
        {{ normalise_expense_type('expense_type') }} AS expense_type_norm
    FROM {{ ref('int_spend_line') }}
    WHERE line_status = 'line'
),

ruled AS (
    SELECT
        expense_types.group_code,
        expense_types.expense_type_norm,
        rules.category
    FROM expense_types
    INNER JOIN {{ ref('expense_category_rules') }} AS rules
        ON REGEXP_MATCHES(
            REGEXP_REPLACE(
                REPLACE(expense_types.expense_type_norm, 'non-pfi', 'nonpfi'), 'non[- ]it\b', 'nonit', 'g'
            ),
            rules.pattern
        )
    QUALIFY ROW_NUMBER() OVER (
            PARTITION BY expense_types.group_code, expense_types.expense_type_norm
            ORDER BY rules.rule_order
        ) = 1
)

SELECT
    expense_types.group_code,
    expense_types.expense_type_norm,
    COALESCE(reviewed.category, ruled.category, 'unmapped') AS category,
    CASE
        WHEN reviewed.category IS NOT NULL THEN 'reviewed'
        WHEN ruled.category IS NOT NULL THEN 'rule'
        ELSE 'unmapped'
    END AS category_source
FROM expense_types
LEFT JOIN {{ ref('map_expense_type') }} AS reviewed
    ON expense_types.group_code = reviewed.group_code
    -- a blank type loads from the seed as null
    AND expense_types.expense_type_norm = COALESCE(reviewed.expense_type, '')
LEFT JOIN ruled
    ON expense_types.group_code = ruled.group_code
    AND expense_types.expense_type_norm = ruled.expense_type_norm
