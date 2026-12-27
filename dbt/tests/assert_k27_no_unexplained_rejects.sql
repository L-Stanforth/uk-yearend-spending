-- K27: every row a loader rejected has been looked at and explained in explained_rejects.
SELECT
    rejects.file_id,
    rejects.row_number,
    rejects.raw_text,
    rejects.reason
FROM {{ source('bronze', 'rejects') }} AS rejects
LEFT JOIN {{ ref('explained_rejects') }} AS explained
    ON rejects.file_id = explained.file_id
    AND rejects.row_number = explained.row_number
WHERE explained.file_id IS NULL
