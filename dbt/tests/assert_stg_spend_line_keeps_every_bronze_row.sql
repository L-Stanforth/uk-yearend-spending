-- Every £25k bronze row reaches silver: a file missing from the manifest or a row with no mapped
-- column would otherwise drop out of the inner joins
SELECT
    (SELECT COUNT(*) FROM {{ source('bronze', 'spend_line_raw') }}) AS bronze_rows,
    (SELECT COUNT(*) FROM {{ ref('stg_spend_line') }}) AS silver_rows
WHERE bronze_rows <> silver_rows
