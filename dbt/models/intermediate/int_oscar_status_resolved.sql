-- Status rule (ADR 0005 rule 4): Confirmed or Locked figures win. A Draft, Submitted or
-- Proposed row is kept only when its key has no Confirmed or Locked row, and is flagged.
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
QUALIFY
    status_code IN ('CONFIRMED', 'LOCKED')
    OR NOT BOOL_OR(status_code IN ('CONFIRMED', 'LOCKED')) OVER (
        PARTITION BY {{ oscar_status_key() }}
    )
