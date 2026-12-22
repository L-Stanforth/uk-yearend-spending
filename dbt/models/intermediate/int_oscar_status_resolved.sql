-- One era per FY and return: a return the selected OSCAR I file holds comes from OSCAR I, and every
-- other return from the in-year files. So 2021-22 takes Plans and R13 from OSCAR I and R0 to R12
-- from the in-year files (ADR 0010).
-- Then the status rule (ADR 0005 rule 4): Confirmed or Locked figures win. A Draft, Submitted or
-- Proposed row is kept only when its key has no Confirmed or Locked row, and is flagged.
WITH oscar1_versions AS (
    SELECT DISTINCT
        fy,
        version_code,
        TRUE AS is_in_oscar1
    FROM {{ ref('stg_oscar') }}
    WHERE source_era = 'oscar1'
)

SELECT
    file_id,
    row_number,
    source_era,
    fy,
    version_code,
    version_kind,
    return_no,
    month_name,
    fiscal_month,
    group_code,
    bx_validation_group_code,
    organisation_code,
    organisation_name,
    organisation_type_code,
    counter_organisation_code,
    segment_code,
    control_budget_l0,
    control_budget_l1,
    control_budget,
    economic_budget_code,
    account_code,
    economic_category_code,
    pesa_economic_group_code,
    esa_group_code,
    status_code,
    type_code,
    data_id,
    effective_at,
    amount_gbp,
    status_code NOT IN ('CONFIRMED', 'LOCKED') AS is_status_fallback
FROM {{ ref('stg_oscar') }}
LEFT JOIN oscar1_versions USING (fy, version_code)
WHERE source_era = 'oscar1'
    OR is_in_oscar1 IS NULL
QUALIFY
    status_code IN ('CONFIRMED', 'LOCKED')
    OR NOT BOOL_OR(status_code IN ('CONFIRMED', 'LOCKED')) OVER (
        PARTITION BY {{ oscar_status_key() }}
    )
