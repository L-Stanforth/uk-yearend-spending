-- One row per OSCAR bronze row, typed and renamed. OSCAR I only for now.
-- Bronze keeps every release of a year; only the file the source list selects is read (ADR 0010).
WITH selected_files AS (
    SELECT manifest.file_id
    FROM {{ source('bronze', 'source_file') }} AS manifest
    INNER JOIN {{ source('source_list', 'oscar1') }} AS source_list
        ON manifest.source_url = source_list.url
    WHERE source_list.is_selected
)

SELECT
    file_id,
    row_number,
    'oscar1' AS source_era,
    YEAR_SHORT_NAME AS fy,
    VERSION_CODE AS version_code,
    CASE
        WHEN VERSION_CODE = 'PLANS' THEN 'plan'
        WHEN regexp_full_match(VERSION_CODE, 'R[0-9]+') THEN 'return'
    END AS version_kind,
    TRY_CAST(regexp_extract(VERSION_CODE, '^R([0-9]+)$', 1) AS INTEGER) AS return_no,
    MONTH_SHORT_NAME AS month_name,
    -- Plans and the R13 year-end adjustments sit in Period 0; April is fiscal month 1
    CASE
        WHEN MONTH_SHORT_NAME LIKE 'Period 0%' THEN 0
        ELSE list_position(
            ['Apr', 'May', 'Jun', 'Jul', 'Aug', 'Sep', 'Oct', 'Nov', 'Dec', 'Jan', 'Feb', 'Mar'],
            left(MONTH_SHORT_NAME, 3)
        )
    END AS fiscal_month,
    regexp_replace(DEPARTMENT_GROUP_CODE, '\.GROUP$', '') AS group_code,
    BX_VALIDATION_GROUP_CODE AS bx_validation_group_code,
    ORGANISATION_CODE AS organisation_code,
    ORGANISATION_LONG_NAME AS organisation_name,
    ORGANISATION_TYPE_CODE AS organisation_type_code,
    COUNTER_ORGANISATION_CODE AS counter_organisation_code,
    SEGMENT_L4_CODE AS segment_code,
    CONTROL_BUDGET_L0_LONG_NAME AS control_budget_l0,
    CONTROL_BUDGET_L1_LONG_NAME AS control_budget_l1,
    ECONOMIC_BUDGET_CODE AS economic_budget_code,
    CHART_OF_ACCOUNTS_L5_CODE AS account_code,
    ECONOMIC_CATEGORY_CODE AS economic_category_code,
    PESA_ECONOMIC_GROUP_CODE AS pesa_economic_group_code,
    ESA_GROUP_CODE AS esa_group_code,
    UPPER(STATUS_CODE) AS status_code,
    TYPE_CODE AS type_code,
    DATA_ID AS data_id,
    CAST(DATA_EFFECTIVE_DATETIME AS TIMESTAMP) AS effective_at,
    -- Published in £ thousands as text such as '-000000014420995.'
    CAST(TRIM(AMOUNT, ' .') AS DECIMAL(18, 0)) * 1000 AS amount_gbp
FROM {{ source('bronze', 'oscar1_raw') }}
WHERE file_id IN (SELECT file_id FROM selected_files)
