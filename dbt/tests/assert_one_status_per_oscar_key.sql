-- No OSCAR key keeps rows at more than one status after the status rule.
SELECT
    {{ oscar_status_key() }},
    COUNT(DISTINCT status_code) AS statuses_kept
FROM {{ ref('int_oscar_status_resolved') }}
GROUP BY
    {{ oscar_status_key() }}
HAVING COUNT(DISTINCT status_code) > 1
