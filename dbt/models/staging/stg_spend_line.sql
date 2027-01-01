-- One row per £25k bronze row. Each file's own columns are mapped to canonical names through
-- spend25k_header_aliases, the lowest alias_rank a file has winning (ADR 0027), and the date and
-- amount are parsed (ADR 0028). Rows that aren't spend lines, such as totals and nil returns, are
-- kept here and flagged in int_spend_line.
{{ config(materialized='table') }}

WITH bronze_rows AS (
    SELECT
        file_id,
        row_number,
        sheet
    FROM {{ source('bronze', 'spend_line_raw') }}
),

cells AS (
    -- Every file has its own columns, so they're unpivoted by name; a column a file lacks is null
    -- and dropped here
    UNPIVOT (SELECT * FROM {{ source('bronze', 'spend_line_raw') }})
    ON COLUMNS(* EXCLUDE (file_id, row_number, sheet))
    INTO NAME source_column VALUE cell
),

chosen AS (
    SELECT
        cells.file_id,
        header_alias.canonical_column,
        ARG_MIN(cells.source_column, header_alias.alias_rank) AS source_column
    FROM cells
    INNER JOIN {{ ref('spend25k_header_aliases') }} AS header_alias
        ON cells.source_column = header_alias.alias
    GROUP BY cells.file_id, header_alias.canonical_column
),

canonical AS (
    SELECT
        cells.file_id,
        cells.row_number,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'department_family') AS department_family,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'entity') AS entity,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'payment_date') AS date_text,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'expense_type') AS expense_type,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'expense_area') AS expense_area,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'supplier') AS supplier,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'transaction_number') AS transaction_number,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'amount') AS amount_text,
        REGEXP_REPLACE(amount_text, '[£$€œ,()\s\x{00A0}?-]|GBP', '', 'g') AS amount_clean,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'description') AS description,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'supplier_postcode') AS supplier_postcode,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'supplier_type') AS supplier_type,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'contract_number') AS contract_number,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'project_code') AS project_code,
        MAX(cells.cell) FILTER (WHERE chosen.canonical_column = 'expenditure_type') AS expenditure_type
    FROM cells
    INNER JOIN chosen
        ON
        cells.file_id = chosen.file_id
        AND cells.source_column = chosen.source_column
    GROUP BY cells.file_id, cells.row_number
),

date_parts AS (
    SELECT
        bronze_rows.file_id,
        bronze_rows.row_number,
        -- "Monday, April 11, 2022" loses its day name
        TRIM(REGEXP_REPLACE(canonical.date_text, '^[A-Za-z]+, ', '')) AS date_clean,
        REGEXP_EXTRACT(
            TRIM(canonical.date_text),
            '^(\d{1,2})[/.-](\d{1,2})[/.-](\d{2}|\d{4})$',
            ['first', 'second', 'year']
        ) AS numeric_parts,
        spend_file.period_start - 31 AS window_start,
        spend_file.period_end + 31 AS window_end,
        (spend_file.period_start - INTERVAL 2 YEAR)::DATE AS earliest_plausible
    FROM bronze_rows
    LEFT JOIN canonical
        ON
        bronze_rows.file_id = canonical.file_id
        AND bronze_rows.row_number = canonical.row_number
    INNER JOIN {{ ref('stg_spend_file') }} AS spend_file
        ON bronze_rows.file_id = spend_file.file_id
),

date_candidates AS (
    SELECT
        date_parts.file_id,
        date_parts.row_number,
        date_parts.window_start,
        date_parts.window_end,
        date_parts.earliest_plausible,
        CASE
            -- An Excel serial number between 2000 and 2030
            WHEN REGEXP_FULL_MATCH(date_parts.date_clean, '\d{5}')
                AND date_parts.date_clean::INTEGER BETWEEN 36526 AND 47848
                THEN DATE '1899-12-30' + date_parts.date_clean::INTEGER
            WHEN REGEXP_FULL_MATCH(date_parts.date_clean, '\d{4}-\d{2}-\d{2}(T.*)?')
                THEN TRY_CAST(LEFT(date_parts.date_clean, 10) AS DATE)
            -- Day, month and year run together: 17102024, 250117
            WHEN
                REGEXP_FULL_MATCH(date_parts.date_clean, '\d{8}')
                THEN TRY_STRPTIME(date_parts.date_clean, '%d%m%Y')::DATE
            WHEN
                REGEXP_FULL_MATCH(date_parts.date_clean, '\d{6}')
                THEN TRY_STRPTIME(date_parts.date_clean, '%d%m%y')::DATE
            ELSE TRY_STRPTIME(
                    date_parts.date_clean,
                    ['%d-%b-%y', '%d-%b-%Y', '%d %B %Y', '%d %b %Y', '%B %d, %Y', '%b %d, %Y']
                )::DATE
        END AS date_unambiguous,
        CASE WHEN numeric_parts.first <> '' THEN
                -- A two-digit year is 20yy
                CASE
                    WHEN LENGTH(numeric_parts.year) = 2 THEN 2000 + numeric_parts.year::INTEGER
                    ELSE numeric_parts.year::INTEGER
                END
        END AS date_year,
        CASE WHEN numeric_parts.first <> '' THEN
                TRY(MAKE_DATE(date_year, numeric_parts.second::INTEGER, numeric_parts.first::INTEGER))
        END AS date_day_first,
        CASE WHEN numeric_parts.first <> '' THEN
                TRY(MAKE_DATE(date_year, numeric_parts.first::INTEGER, numeric_parts.second::INTEGER))
        END AS date_month_first,
        -- The date when there's only one reading of it
        COALESCE(
            date_unambiguous,
            CASE
                WHEN date_day_first IS NULL OR date_month_first IS NULL
                    THEN COALESCE(date_day_first, date_month_first)
            END
        ) AS date_single,
        COALESCE(date_day_first BETWEEN window_start AND window_end, FALSE) AS is_day_first_in_window,
        COALESCE(date_month_first BETWEEN window_start AND window_end, FALSE) AS is_month_first_in_window
    FROM date_parts
),

file_date_order AS (
    SELECT
        file_id,
        -- A file whose dates mostly fall outside its own months (IOPC's repeat the year so far) can't be
        -- read by its months: dates that only read one way (25/05/2024, 05/25/2024) settle its order
        -- when they agree (ADR 0038)
        CASE
            WHEN COUNT(*) FILTER (WHERE date_single BETWEEN window_start AND window_end)
                >= 0.5 * COUNT(date_single)
                THEN NULL
            WHEN COUNT(*) FILTER (WHERE date_day_first IS NOT NULL AND date_month_first IS NULL) = 0
                AND COUNT(*) FILTER (WHERE date_month_first IS NOT NULL AND date_day_first IS NULL) > 0
                THEN TRUE
            WHEN COUNT(*) FILTER (WHERE date_month_first IS NOT NULL AND date_day_first IS NULL) = 0
                AND COUNT(*) FILTER (WHERE date_day_first IS NOT NULL AND date_month_first IS NULL) > 0
                THEN FALSE
        END AS is_month_first_only,
        -- Otherwise month first when more of its dates fall in its own months (±31 days) that way
        COUNT(*) FILTER (WHERE is_month_first_in_window)
        > COUNT(*) FILTER (WHERE is_day_first_in_window) AS is_month_first
    FROM date_candidates
    GROUP BY file_id
),

dates AS (
    SELECT
        date_candidates.file_id,
        date_candidates.row_number,
        date_candidates.earliest_plausible,
        date_candidates.window_end,
        COALESCE(
            date_candidates.date_unambiguous,
            CASE
                WHEN date_candidates.date_day_first IS NULL OR date_candidates.date_month_first IS NULL
                    THEN COALESCE(date_candidates.date_day_first, date_candidates.date_month_first)
                WHEN file_date_order.is_month_first_only THEN date_candidates.date_month_first
                WHEN NOT file_date_order.is_month_first_only THEN date_candidates.date_day_first
                -- A file that mixes the two: take the reading in the file's months, else its majority
                WHEN date_candidates.is_day_first_in_window <> date_candidates.is_month_first_in_window
                    THEN CASE
                            WHEN date_candidates.is_day_first_in_window THEN date_candidates.date_day_first
                            ELSE date_candidates.date_month_first
                        END
                WHEN file_date_order.is_month_first THEN date_candidates.date_month_first
                ELSE date_candidates.date_day_first
            END
        ) AS date_read
    FROM date_candidates
    INNER JOIN file_date_order
        ON date_candidates.file_id = file_date_order.file_id
)

SELECT
    bronze_rows.file_id,
    bronze_rows.row_number,
    bronze_rows.sheet,
    spend_file.group_code,
    spend_file.page,
    spend_file.url,
    spend_file.period_start,
    spend_file.period_end,
    canonical.department_family,
    canonical.entity,
    canonical.expense_type,
    canonical.expense_area,
    canonical.supplier,
    canonical.transaction_number,
    canonical.description,
    canonical.supplier_postcode,
    canonical.supplier_type,
    canonical.contract_number,
    canonical.project_code,
    canonical.expenditure_type,
    canonical.date_text,
    canonical.amount_text,
    -- A date more than two years before the file's months (IOPC's go back 18 months) or more than
    -- 31 days after them is a typo (22/03/0223, 30/07/04 in July 2024)
    CASE WHEN dates.date_read BETWEEN dates.earliest_plausible AND dates.window_end THEN dates.date_read END
        AS payment_date,
    -- £, œ (a £ read in the wrong code page), $, € and GBP are display formats: amounts are pounds.
    -- A stray ? and non-breaking spaces go too (\s doesn't match those).
    -- Brackets and a minus before or after the number make it negative. Anything else that isn't
    -- a number, a bare "-" or a reference in the wrong column, is null.
    CASE WHEN REGEXP_FULL_MATCH(canonical.amount_clean, '\d+(\.\d*)?|\.\d+') THEN
            TRY_CAST(
                ROUND(
                    CASE
                        WHEN
                            REGEXP_MATCHES(canonical.amount_text, '\(|-\s*[£$€œ]?\s*\d|\d\s*-\s*$')
                            THEN -1
                        ELSE 1
                    END
                    * canonical.amount_clean::DOUBLE,
                    2
                ) AS DECIMAL(18, 2)
            )
    END AS amount_gbp,
    CASE
        WHEN payment_date IS NOT NULL THEN DATE_TRUNC('month', payment_date)::DATE
        -- No date: a file of one month still says which month the line is in
        WHEN DATE_TRUNC('month', spend_file.period_start) = DATE_TRUNC('month', spend_file.period_end)
            THEN spend_file.period_start
    END AS spend_month,
    CASE
        WHEN payment_date IS NOT NULL THEN 'payment date'
        WHEN spend_month IS NOT NULL THEN 'file'
    END AS spend_month_source,
    PRINTF(
        '%d-%02d',
        YEAR(spend_month) - CASE WHEN MONTH(spend_month) < 4 THEN 1 ELSE 0 END,
        (YEAR(spend_month) + CASE WHEN MONTH(spend_month) < 4 THEN 0 ELSE 1 END) % 100
    ) AS fy
FROM bronze_rows
INNER JOIN {{ ref('stg_spend_file') }} AS spend_file
    ON bronze_rows.file_id = spend_file.file_id
LEFT JOIN canonical
    ON
    bronze_rows.file_id = canonical.file_id
    AND bronze_rows.row_number = canonical.row_number
INNER JOIN dates
    ON
    bronze_rows.file_id = dates.file_id
    AND bronze_rows.row_number = dates.row_number
