-- Non-pay is RDEL minus pay (doc 03), so every RDEL group-year has a pay and a non-pay row
-- that add up to the all row in every month, within £1.
{% set amount_columns = [
    'apr_gbp', 'may_gbp', 'jun_gbp', 'jul_gbp', 'aug_gbp', 'sep_gbp',
    'oct_gbp', 'nov_gbp', 'dec_gbp', 'jan_gbp', 'feb_gbp', 'mar_gbp',
    'mar_first_reported_gbp', 'period_0_gbp'
] %}
WITH gaps AS (
    SELECT
        group_code,
        fy,
        {% for column in amount_columns %}
            SUM(CASE WHEN cost_type = 'all' THEN {{ column }} ELSE -{{ column }} END) AS {{ column }}_gap,
        {% endfor %}
        COUNT(*) AS cost_type_rows
    FROM {{ ref('mart_phasing') }}
    WHERE control_budget = 'RDEL'
    GROUP BY
        group_code,
        fy
)

SELECT
    group_code,
    fy,
    cost_type_rows
FROM gaps
WHERE cost_type_rows <> 3
    {% for column in amount_columns %}
        OR ABS({{ column }}_gap) > 1
    {% endfor %}
