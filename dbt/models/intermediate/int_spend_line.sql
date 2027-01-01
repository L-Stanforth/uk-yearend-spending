-- One row per £25k bronze row with what it is (line_status), whether its transaction reaches
-- £25,000 and the OSCAR organisation it maps to (ADR 0028). Only line_status = 'line' is spend:
-- the rest is kept, labelled with why it was left out.
WITH spend_lines AS (
    SELECT
        file_id,
        row_number,
        sheet,
        group_code,
        page,
        url,
        period_start,
        period_end,
        department_family,
        entity,
        expense_type,
        expense_area,
        supplier,
        transaction_number,
        description,
        supplier_postcode,
        supplier_type,
        contract_number,
        project_code,
        expenditure_type,
        date_text,
        amount_text,
        payment_date,
        amount_gbp,
        spend_month,
        spend_month_source,
        fy,
        LOWER(REGEXP_REPLACE(TRIM(COALESCE(entity, '')), '\s+', ' ', 'g')) AS entity_key,
        NULLIF(TRIM(supplier), '') IS NULL AS is_supplier_blank
    FROM {{ ref('stg_spend_line') }}
),

file_facts AS (
    SELECT
        file_id,
        SUM(ABS(amount_gbp)) FILTER (WHERE payment_date IS NOT NULL) AS dated_total_gbp,
        -- A row with no entity belongs to whatever the rest of its file names (HMPPS, Cafcass)
        MODE(entity_key ORDER BY entity_key) FILTER (WHERE entity_key <> '') AS file_entity_key
    FROM spend_lines
    GROUP BY file_id
),

file_order AS (
    -- Later files come later: by the months they cover, then by URL so the order is fixed
    SELECT
        file_id,
        ROW_NUMBER() OVER (PARTITION BY group_code ORDER BY period_end, period_start, url) AS file_rank
    FROM {{ ref('stg_spend_file') }}
),

classified AS (
    SELECT
        spend_lines.*,
        CASE
            WHEN spend_lines.entity_key = '' THEN COALESCE(file_facts.file_entity_key, '') ELSE
                spend_lines.entity_key
        END
            AS resolved_entity_key,
        file_order.file_rank,
        CASE
            WHEN spend_lines.amount_gbp IS NULL THEN 'no amount'
            -- A total or control row: no date, and no supplier or a large share of the file
            WHEN
                spend_lines.payment_date IS NULL
                AND (
                    spend_lines.is_supplier_blank
                    OR ABS(spend_lines.amount_gbp) >= 0.05 * file_facts.dated_total_gbp
                )
                THEN 'total row'
            -- DfE's monthly payment to its own funding agency, whose payments are in the same files
            WHEN spend_lines.description ILIKE '%including funding payment to education%'
                THEN 'internal transfer'
        END AS excluded_as
    FROM spend_lines
    INNER JOIN file_facts
        ON spend_lines.file_id = file_facts.file_id
    INNER JOIN file_order
        ON spend_lines.file_id = file_order.file_id
),

repeats AS (
    -- A line in a later file of the same department counts there: IOPC's monthly files repeat
    -- the year so far. Identical lines within one file all stay.
    SELECT
        file_id,
        row_number,
        file_rank < MAX(file_rank) OVER (
            PARTITION BY
                group_code,
                payment_date,
                LOWER(TRIM(supplier)),
                amount_gbp,
                TRIM(COALESCE(transaction_number, '')),
                -- A transaction number is enough: a republished batch can carry other labels
                CASE WHEN COALESCE(TRIM(transaction_number), '') = '' THEN LOWER(TRIM(expense_type)) END,
                CASE WHEN COALESCE(TRIM(transaction_number), '') = '' THEN resolved_entity_key END
        ) AS is_in_later_file
    FROM classified
    WHERE excluded_as IS NULL AND payment_date IS NOT NULL
),

statused AS (
    SELECT
        classified.*,
        COALESCE(
            classified.excluded_as, CASE WHEN repeats.is_in_later_file THEN 'in a later file' END, 'line'
        ) AS line_status
    FROM classified
    LEFT JOIN repeats
        ON
        classified.file_id = repeats.file_id
        AND classified.row_number = repeats.row_number
),

transactions AS (
    -- The £25k threshold applies per transaction, so a split invoice counts whole and DfT's lines
    -- over £500 don't; with no transaction number, the line is the transaction
    SELECT
        file_id,
        row_number,
        ABS(
            SUM(amount_gbp) OVER (
                PARTITION BY file_id, COALESCE(NULLIF(TRIM(transaction_number), ''), 'row ' || row_number)
            )
        ) >= 25000 AS is_25k_transaction
    FROM statused
    WHERE line_status = 'line'
),

mapped AS (
    SELECT
        statused.file_id,
        statused.row_number,
        org_map.organisation_code,
        org_map.group_code IS NOT NULL AS is_entity_mapped
    FROM statused
    LEFT JOIN {{ ref('map_source_org') }} AS org_map
        ON
        statused.group_code = org_map.group_code
        AND statused.resolved_entity_key = COALESCE(org_map.entity, '')
        AND (org_map.page IS NULL OR statused.page = org_map.page)
        AND COALESCE(
            statused.payment_date, statused.period_start
        ) BETWEEN org_map.valid_from AND org_map.valid_to
    -- A row for the file's own page wins over the department's general row
    QUALIFY ROW_NUMBER()
            OVER (PARTITION BY statused.file_id, statused.row_number ORDER BY org_map.page NULLS LAST)
        = 1
)

SELECT
    statused.file_id,
    statused.row_number,
    statused.sheet,
    statused.group_code,
    statused.page,
    statused.period_start,
    statused.period_end,
    statused.department_family,
    statused.entity,
    statused.resolved_entity_key,
    statused.expense_type,
    statused.expense_area,
    statused.supplier,
    statused.transaction_number,
    statused.description,
    statused.supplier_postcode,
    statused.supplier_type,
    statused.contract_number,
    statused.project_code,
    statused.expenditure_type,
    statused.date_text,
    statused.amount_text,
    statused.payment_date,
    statused.amount_gbp,
    statused.spend_month,
    statused.spend_month_source,
    statused.fy,
    statused.line_status,
    transactions.is_25k_transaction,
    mapped.organisation_code,
    mapped.is_entity_mapped
FROM statused
INNER JOIN mapped
    ON
    statused.file_id = mapped.file_id
    AND statused.row_number = mapped.row_number
LEFT JOIN transactions
    ON
    statused.file_id = transactions.file_id
    AND statused.row_number = transactions.row_number
