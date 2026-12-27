-- One row per OSCAR bronze row, typed and renamed into the same columns for both source eras:
-- OSCAR I extracts and the in-year returns. Bronze keeps every release of a year; only the files
-- the source lists select are read (ADR 0010). Where both eras hold a return (2021-22 R13), both
-- are kept here for the era cross-check, and int_oscar_status_resolved picks one.
WITH selected_files AS (
    SELECT manifest.file_id
    FROM {{ source('bronze', 'source_file') }} AS manifest
    INNER JOIN {{ source('source_list', 'oscar1') }} AS source_list
        ON manifest.source_url = source_list.url
    WHERE source_list.is_selected

    UNION ALL

    SELECT manifest.file_id
    FROM {{ source('bronze', 'source_file') }} AS manifest
    INNER JOIN {{ source('source_list', 'oscar2_inyear') }} AS source_list
        ON manifest.source_url = source_list.url
    WHERE source_list.is_selected
),

oscar1 AS (
    SELECT
        file_id,
        row_number,
        'oscar1' AS source_era,
        YEAR_SHORT_NAME AS fy,
        VERSION_CODE AS version_code,
        MONTH_SHORT_NAME AS month_name,
        -- Plans and the R13 year-end adjustments sit in Period 0; April is fiscal month 1
        CASE
            WHEN MONTH_SHORT_NAME LIKE 'Period 0%' THEN 0
            ELSE LIST_POSITION(
                    ['Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Jan', 'Feb', 'Mar'],
                    LEFT(MONTH_SHORT_NAME, 3)
                )
        END AS fiscal_month,
        CASE CONTROL_BUDGET_L0_LONG_NAME
            WHEN 'DEPARTMENTAL EXPENDITURE LIMITS' THEN 'DEL'
            WHEN 'ANNUALLY MANAGED EXPENDITURE' THEN 'AME'
            WHEN 'NON-BUDGET' THEN 'NON-BUDGET'
        END AS budget_type,
        -- Published in £ thousands as text such as '-000000014420995.'
        CAST(TRIM(AMOUNT, ' .') AS DECIMAL(38, 20)) AS amount_thousands,
        CAST(DATA_EFFECTIVE_DATETIME AS TIMESTAMP) AS effective_at,
        DEPARTMENT_GROUP_CODE,
        BX_VALIDATION_GROUP_CODE,
        ORGANISATION_CODE,
        ORGANISATION_LONG_NAME,
        ORGANISATION_TYPE_CODE,
        COUNTER_ORGANISATION_CODE,
        SEGMENT_L4_CODE,
        CONTROL_BUDGET_L0_LONG_NAME,
        CONTROL_BUDGET_L1_LONG_NAME,
        ECONOMIC_BUDGET_CODE,
        ECONOMIC_RINGFENCE_CODE,
        CHART_OF_ACCOUNTS_L5_CODE,
        ECONOMIC_CATEGORY_CODE,
        PESA_ECONOMIC_GROUP_CODE,
        ESA_GROUP_CODE,
        STATUS_CODE,
        TYPE_CODE,
        DATA_ID
    FROM {{ source('bronze', 'oscar1_raw') }}
    WHERE file_id IN (SELECT selected_files.file_id FROM selected_files)
),

inyear AS (
    SELECT
        file_id,
        row_number,
        'oscar2_inyear' AS source_era,
        -- Written 202122 here, 2021-22 in OSCAR I
        LEFT(YEAR_SHORT_NAME, 4) || '-' || RIGHT(YEAR_SHORT_NAME, 2) AS fy,
        -- The return number is only in the file name (R00); OSCAR I and the release calendar write R0
        'R' || CAST(CAST(SUBSTR(return_code, 2) AS INTEGER) AS VARCHAR) AS version_code,
        MONTH_SHORT_NAME AS month_name,
        -- P01 to P12; there is no Period 0
        CAST(SUBSTR(MONTH_SHORT_NAME, 2) AS INTEGER) AS fiscal_month,
        -- L1 holds what OSCAR I's L0 does (DEL), and L0 the admin and programme split
        CASE CONTROL_BUDGET_L1_LONG_NAME
            WHEN 'DEL' THEN 'DEL'
            WHEN 'AME' THEN 'AME'
            WHEN 'NON-BUDGET' THEN 'NON-BUDGET'
        END AS budget_type,
        -- Published in £ thousands as decimal text such as '13260.834999999999'
        CAST(AMOUNT AS DECIMAL(38, 20)) AS amount_thousands,
        CAST(NULLIF(DATA_EFFECTIVE_DATETIME, '') AS TIMESTAMP) AS effective_at,
        DEPARTMENT_GROUP_CODE,
        BX_VALIDATION_GROUP_CODE,
        ORGANISATION_CODE,
        ORGANISATION_LONG_NAME,
        ORGANISATION_TYPE_CODE,
        COUNTER_ORGANISATION_CODE,
        SEGMENT_L4_CODE,
        CONTROL_BUDGET_L0_LONG_NAME,
        CONTROL_BUDGET_L1_LONG_NAME,
        ECONOMIC_BUDGET_CODE,
        ECONOMIC_RINGFENCE_CODE,
        CHART_OF_ACCOUNTS_L5_CODE,
        ECONOMIC_CATEGORY_CODE,
        PESA_ECONOMIC_GROUP_CODE,
        ESA_GROUP_CODE,
        STATUS_CODE,
        TYPE_CODE,
        DATA_ID
    FROM {{ source('bronze', 'oscar2_inyear_raw') }}
    WHERE file_id IN (SELECT selected_files.file_id FROM selected_files)
),

both_eras AS (
    SELECT * FROM oscar1
    UNION ALL BY NAME
    SELECT * FROM inyear
)

SELECT
    file_id,
    row_number,
    source_era,
    fy,
    version_code,
    CASE
        WHEN version_code = 'PLANS' THEN 'plan'
        WHEN REGEXP_FULL_MATCH(version_code, 'R[0-9]+') THEN 'return'
    END AS version_kind,
    TRY_CAST(REGEXP_EXTRACT(version_code, '^R([0-9]+)$', 1) AS INTEGER) AS return_no,
    month_name,
    fiscal_month,
    REGEXP_REPLACE(DEPARTMENT_GROUP_CODE, '\.GROUP$', '') AS group_code,
    BX_VALIDATION_GROUP_CODE AS bx_validation_group_code,
    ORGANISATION_CODE AS organisation_code,
    ORGANISATION_LONG_NAME AS organisation_name,
    ORGANISATION_TYPE_CODE AS organisation_type_code,
    COUNTER_ORGANISATION_CODE AS counter_organisation_code,
    SEGMENT_L4_CODE AS segment_code,
    CONTROL_BUDGET_L0_LONG_NAME AS control_budget_l0,
    CONTROL_BUDGET_L1_LONG_NAME AS control_budget_l1,
    CASE
        WHEN budget_type = 'DEL' AND ECONOMIC_BUDGET_CODE = 'CAPITAL' THEN 'CDEL'
        -- DEL rows coded neither resource nor capital count in RDEL, as control totals count them (V7)
        WHEN budget_type = 'DEL' THEN 'RDEL'
        ELSE budget_type
    END AS control_budget,
    ECONOMIC_BUDGET_CODE AS economic_budget_code,
    -- RINGFENCED holds depreciation and impairments, which RDEL excluding depreciation leaves out
    ECONOMIC_RINGFENCE_CODE AS economic_ringfence_code,
    CHART_OF_ACCOUNTS_L5_CODE AS account_code,
    ECONOMIC_CATEGORY_CODE AS economic_category_code,
    PESA_ECONOMIC_GROUP_CODE AS pesa_economic_group_code,
    ESA_GROUP_CODE AS esa_group_code,
    UPPER(STATUS_CODE) AS status_code,
    TYPE_CODE AS type_code,
    DATA_ID AS data_id,
    effective_at,
    -- Rounded once, to the penny, which also drops the float noise in the in-year text
    CAST(amount_thousands * 1000 AS DECIMAL(18, 2)) AS amount_gbp
FROM both_eras
