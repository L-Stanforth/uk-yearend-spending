-- K27: every row a loader rejected has been looked at and explained in explained_rejects.
WITH rejects AS (
    SELECT
        file_id,
        row_number,
        raw_text,
        reason
    FROM {{ source('bronze', 'rejects') }}
    UNION ALL
    SELECT
        file_id,
        row_number,
        raw_text,
        reason
    FROM {{ source('bronze', 'spend_reject') }}
)

SELECT
    rejects.file_id,
    rejects.row_number,
    rejects.raw_text,
    rejects.reason
FROM rejects
LEFT JOIN {{ ref('explained_rejects') }} AS explained
    ON rejects.file_id = explained.file_id
    AND rejects.row_number = explained.row_number
WHERE explained.file_id IS NULL
