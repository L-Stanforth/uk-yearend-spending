-- K27 (doc 03 section 4): rejected rows ÷ rows read for every file in bronze, from its manifest, with the
-- rejects (OSCAR's and the £25k files') that explained_rejects accounts for. The target is no unexplained reject.
WITH rejects AS (
    SELECT
        file_id,
        row_number
    FROM {{ source('bronze', 'rejects') }}
    UNION ALL
    SELECT
        file_id,
        row_number
    FROM {{ source('bronze', 'spend_reject') }}
),

explained AS (
    SELECT
        rejects.file_id,
        COUNT(*) AS rows_explained
    FROM rejects
    INNER JOIN {{ ref('explained_rejects') }} AS explained
        ON rejects.file_id = explained.file_id
        AND rejects.row_number = explained.row_number
    GROUP BY rejects.file_id
)

SELECT
    manifest.file_id,
    manifest.source_era,
    manifest.source_url,
    manifest.zip_member,
    manifest.return_label,
    manifest.rows_read,
    manifest.rows_loaded,
    manifest.rows_rejected,
    COALESCE(explained.rows_explained, 0) AS rows_explained,
    manifest.rows_rejected - COALESCE(explained.rows_explained, 0) AS rows_unexplained,
    manifest.rows_rejected / NULLIF(manifest.rows_read, 0) AS reject_rate
FROM {{ source('bronze', 'source_file') }} AS manifest
LEFT JOIN explained
    ON manifest.file_id = explained.file_id
