-- One row per OSCAR II annual outturn row from the files the source list selects, typed and named as in
-- stg_oscar, so the status key macro applies unchanged. The annual files hold version Outturn at month
-- P00 only: one figure per row for the whole year, on the release's current department boundaries.
WITH selected_files AS (
    SELECT manifest.file_id
    FROM {{ source('bronze', 'source_file') }} AS manifest
    INNER JOIN {{ source('source_list', 'oscar2_annual') }} AS source_list
        ON manifest.source_url = source_list.url
    WHERE source_list.is_selected
)

SELECT
    file_id,
    row_number,
    -- Written 202526 here, as in the in-year files
    LEFT(YEAR_SHORT_NAME, 4) || '-' || RIGHT(YEAR_SHORT_NAME, 2) AS fy,
    VERSION_CODE AS version_code,
    CAST(SUBSTR(MONTH_SHORT_NAME, 2) AS INTEGER) AS fiscal_month,
    REGEXP_REPLACE(DEPARTMENT_GROUP_CODE, '\.GROUP$', '') AS group_code,
    PESA_GROUP_CODE AS pesa_group_code,
    ORGANISATION_CODE AS organisation_code,
    COUNTER_ORGANISATION_CODE AS counter_organisation_code,
    SEGMENT_L4_CODE AS segment_code,
    CONTROL_BUDGET_L0_LONG_NAME AS control_budget_l0,
    CONTROL_BUDGET_L1_LONG_NAME AS control_budget_l1,
    ECONOMIC_BUDGET_CODE AS economic_budget_code,
    ECONOMIC_RINGFENCE_CODE AS economic_ringfence_code,
    CHART_OF_ACCOUNTS_L5_CODE AS account_code,
    ECONOMIC_GROUP_CODE AS economic_group_code,
    UPPER(STATUS_CODE) AS status_code,
    TYPE_CODE AS type_code,
    -- £ thousands as decimal text, rounded once to the penny as in stg_oscar
    CAST(CAST(AMOUNT AS DECIMAL(38, 20)) * 1000 AS DECIMAL(18, 2)) AS amount_gbp
FROM {{ source('bronze', 'oscar2_annual_raw') }}
WHERE file_id IN (SELECT selected_files.file_id FROM selected_files)
