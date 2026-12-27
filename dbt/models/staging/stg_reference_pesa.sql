-- One row per figure in the PESA and Public Spending Statistics workbooks the source list selects, with
-- the edition's release month. department is the row label without its footnote marker or trailing
-- space, so "Scottish Government (1)" and "MHCLG - Local Government " match the department map;
-- row_label stays exactly as published.
SELECT
    CAST(source_list.release AS VARCHAR) AS release,
    pesa_raw.file_id,
    pesa_raw.row_number,
    pesa_raw.table_id,
    pesa_raw.table_title,
    pesa_raw.unit,
    pesa_raw.section,
    pesa_raw.row_label,
    TRIM(REGEXP_REPLACE(pesa_raw.row_label, '\(\d+\)\s*$', '')) AS department,
    pesa_raw.fy,
    pesa_raw.fy_status,
    pesa_raw.value,
    -- A dash is nil
    CAST(
        CASE WHEN pesa_raw.value = '-' THEN 0 ELSE CAST(pesa_raw.value AS DECIMAL(38, 6)) END
        * CASE pesa_raw.unit WHEN '£ million' THEN 1000000 WHEN '£ billion' THEN 1000000000 END
        AS DECIMAL(18, 2)
    ) AS value_gbp
FROM {{ source('bronze', 'reference_pesa_raw') }} AS pesa_raw
INNER JOIN {{ source('bronze', 'source_file') }} AS manifest
    ON pesa_raw.file_id = manifest.file_id
INNER JOIN {{ source('source_list', 'reference_pesa') }} AS source_list
    ON manifest.source_url = source_list.url
WHERE source_list.is_selected
