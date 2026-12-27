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
    oscar.file_id,
    oscar.row_number,
    oscar.source_era,
    fy,
    version_code,
    oscar.version_kind,
    oscar.return_no,
    oscar.month_name,
    oscar.fiscal_month,
    oscar.group_code,
    oscar.bx_validation_group_code,
    oscar.organisation_code,
    oscar.organisation_name,
    oscar.organisation_type_code,
    oscar.counter_organisation_code,
    oscar.segment_code,
    oscar.control_budget_l0,
    oscar.control_budget_l1,
    oscar.control_budget,
    oscar.economic_budget_code,
    oscar.economic_ringfence_code,
    oscar.account_code,
    oscar.economic_category_code,
    oscar.pesa_economic_group_code,
    oscar.esa_group_code,
    oscar.status_code,
    oscar.type_code,
    oscar.data_id,
    oscar.effective_at,
    oscar.amount_gbp,
    oscar.status_code NOT IN ('CONFIRMED', 'LOCKED') AS is_status_fallback
FROM {{ ref('stg_oscar') }} AS oscar
LEFT JOIN oscar1_versions USING (fy, version_code)
WHERE oscar.source_era = 'oscar1'
    OR oscar1_versions.is_in_oscar1 IS NULL
QUALIFY
    oscar.status_code IN ('CONFIRMED', 'LOCKED')
    OR NOT BOOL_OR(oscar.status_code IN ('CONFIRMED', 'LOCKED')) OVER (
        PARTITION BY {{ oscar_status_key() }}
    )
