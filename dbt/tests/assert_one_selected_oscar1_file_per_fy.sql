-- ADR 0010: the source list selects exactly one OSCAR I file per FY, so no year is counted
-- twice or dropped.
SELECT
    fy,
    COUNT(*) FILTER (WHERE is_selected) AS selected_files
FROM {{ source('source_list', 'oscar1') }}
GROUP BY fy
HAVING COUNT(*) FILTER (WHERE is_selected) <> 1
