-- Every spend line's department, entity and date has a map_source_org row, so a new entity
-- spelling fails here rather than leaving the matched scope unnoticed
SELECT
    group_code,
    resolved_entity_key,
    COUNT(*) AS line_count,
    SUM(amount_gbp) AS amount_gbp
FROM {{ ref('int_spend_line') }}
WHERE line_status = 'line' AND NOT is_entity_mapped
GROUP BY group_code, resolved_entity_key
