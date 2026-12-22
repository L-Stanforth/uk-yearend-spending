-- T3 (ADR 0006 section 1): capitalised staff costs (ESA-P51) sit in CDEL, so the pay
-- slice of RDEL can't contain any.
SELECT
    file_id,
    row_number,
    account_code
FROM {{ ref('stg_oscar') }}
WHERE control_budget_l0 = 'DEPARTMENTAL EXPENDITURE LIMITS'
    AND economic_budget_code = 'RESOURCE'
    AND esa_group_code = 'ESA-P51'
    AND pesa_economic_group_code = 'STAFF COSTS'
