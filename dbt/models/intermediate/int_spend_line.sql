-- One row per £25k bronze row with what it is (line_status) and the OSCAR organisation it maps to
-- (ADR 0028). Only line_status = 'line' is spend, whatever its size: the rest is kept, labelled
-- with why it was left out.
WITH named_lines AS (
    -- DHSC cut supplier names in five files (ADR 0035); stg_spend_line keeps them as published
    SELECT spend_line.* REPLACE (COALESCE(restored.supplier, spend_line.supplier) AS supplier)
    FROM {{ ref('stg_spend_line') }} AS spend_line
    LEFT JOIN {{ ref('int_restored_supplier') }} AS restored
        ON
        spend_line.file_id = restored.file_id
        AND spend_line.row_number = restored.row_number
),

spend_lines AS (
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
    FROM named_lines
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
        COALESCE(NULLIF(spend_lines.entity_key, ''), file_facts.file_entity_key, '') AS resolved_entity_key,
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
            -- DfE's monthly payment to its own funding agency, whose payments are in the same files, worded
            -- "including (any) funding payment" to July 2021. From August 2021 the row only "may include" it,
            -- so it stays as redacted payments (ADR 0038).
            WHEN spend_lines.description ILIKE '%including%funding payment to education%'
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
        CASE
            WHEN payment_date IS NOT NULL
                THEN file_rank < MAX(file_rank) OVER (
                        PARTITION BY
                            group_code,
                            payment_date,
                            LOWER(TRIM(supplier)),
                            amount_gbp,
                            TRIM(COALESCE(transaction_number, '')),
                            -- A transaction number is enough: a republished batch can carry other labels
                            CASE
                                WHEN COALESCE(TRIM(transaction_number), '') = ''
                                    THEN LOWER(TRIM(expense_type))
                            END,
                            CASE WHEN COALESCE(TRIM(transaction_number), '') = '' THEN resolved_entity_key END
                    )
            -- With no date, the transaction number has to match, whatever date the later file gives: an
            -- invoice listed before it was paid, or a date lost from some of the files (ADR 0041)
            WHEN TRIM(transaction_number) <> ''
                THEN file_rank < MAX(file_rank) OVER (
                        PARTITION BY group_code, LOWER(TRIM(supplier)), amount_gbp, TRIM(transaction_number)
                    )
        END AS is_in_later_file
    FROM classified
    WHERE excluded_as IS NULL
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
    mapped.organisation_code,
    mapped.is_entity_mapped
FROM statused
INNER JOIN mapped
    ON
    statused.file_id = mapped.file_id
    AND statused.row_number = mapped.row_number
