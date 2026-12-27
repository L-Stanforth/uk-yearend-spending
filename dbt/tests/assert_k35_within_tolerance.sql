{{ config(severity = 'warn') }}
-- K35: lists every department and FY where OSCAR group RDEL pay misses the accounts' staff costs by
-- more than ±10% (ADR 0006), or either side is missing. Rows with an expected_difference in
-- pay_accounts_check (DfE's academies, DfT 2018-19's Network Rail) stay in mart_pay_accounts with their
-- reason and aren't listed here (ADR 0016).
SELECT
    department,
    fy,
    oscar_source,
    oscar_rdel_pay_gbp,
    accounts_staff_costs_gbp,
    k35_ratio,
    oscar_rdel_ame_pay_gbp
FROM {{ ref('mart_pay_accounts') }}
WHERE expected_difference IS NULL
    AND is_within_tolerance IS NOT TRUE
