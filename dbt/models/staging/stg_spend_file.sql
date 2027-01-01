-- One row per £25k file in bronze, with the department, months and GOV.UK page the discovery
-- recorded for it. A file whose bytes match one already loaded isn't in bronze under its own URL
-- (ADR 0027), so it has no row here.
SELECT
    loaded.file_id,
    listed.group_code,
    listed.title,
    listed.page,
    listed.url,
    STRPTIME(listed.period_start, '%Y-%m')::DATE AS period_start,
    LAST_DAY(STRPTIME(listed.period_end, '%Y-%m')::DATE) AS period_end
FROM {{ source('bronze', 'source_file') }} AS loaded
INNER JOIN {{ source('source_list', 'spend25k') }} AS listed
    ON loaded.source_url = listed.url
WHERE loaded.source_era = 'spend_line'
