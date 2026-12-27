-- Each FY's Plans and each of its returns come from one source file, so from one era (OSCAR I
-- wherever its selected file holds the return, ADR 0010) and are never counted twice.
SELECT
    fy,
    version_code,
    COUNT(DISTINCT source_era) AS eras,
    COUNT(DISTINCT file_id) AS files
FROM {{ ref('int_oscar_status_resolved') }}
GROUP BY
    fy,
    version_code
HAVING COUNT(DISTINCT file_id) > 1
