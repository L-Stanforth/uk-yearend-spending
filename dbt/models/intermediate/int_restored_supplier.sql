-- The full supplier name for a £25k line whose file cut names at 20 characters (ADR 0035): the same
-- department's name that begins with the cut one. The postcode comes first, because the cut name of a
-- hospital trust can be its university's. Never published.
WITH supplier_lines AS (
    SELECT
        file_id,
        row_number,
        group_code,
        supplier,
        UPPER(TRIM(supplier)) AS supplier_key,
        REPLACE(UPPER(supplier_postcode), ' ', '') AS postcode
    FROM {{ ref('stg_spend_line') }}
    WHERE TRIM(supplier) <> ''
),

cut_files AS (
    -- Two thirds or more of the names in DHSC's five cut files have exactly 20 characters. In every
    -- other file it's a fifth or less
    SELECT file_id
    FROM supplier_lines
    GROUP BY file_id
    HAVING
        COUNT(DISTINCT supplier_key) >= 10
        AND COUNT(DISTINCT supplier_key) FILTER (WHERE LENGTH(supplier_key) = 20)
        > 0.5 * COUNT(DISTINCT supplier_key)
),

full_names AS (
    SELECT
        group_code,
        postcode,
        supplier,
        -- A name cut at a space lost that too
        RTRIM(LEFT(supplier_key, 20)) AS cut_key,
        COUNT(*) AS line_count
    FROM supplier_lines
    WHERE
        LENGTH(supplier_key) > 20
        AND file_id NOT IN (SELECT cut_files.file_id FROM cut_files)
    GROUP BY group_code, postcode, supplier, cut_key
)

SELECT
    cut_line.file_id,
    cut_line.row_number,
    full_names.supplier
FROM supplier_lines AS cut_line
INNER JOIN cut_files
    ON cut_line.file_id = cut_files.file_id
INNER JOIN full_names
    ON cut_line.group_code = full_names.group_code
    AND cut_line.supplier_key = full_names.cut_key
QUALIFY
    ROW_NUMBER() OVER (
        PARTITION BY cut_line.file_id, cut_line.row_number
        ORDER BY
            COALESCE(cut_line.postcode = full_names.postcode, FALSE) DESC,
            full_names.line_count DESC,
            full_names.supplier ASC
    ) = 1
