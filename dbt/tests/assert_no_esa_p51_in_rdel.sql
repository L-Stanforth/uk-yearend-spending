-- T3: no ESA-P51 (capitalised) rows in the controllable RDEL slice. The 2019-20 rows coded
-- ESA-P51 in RDEL are all disposal accounts, which leave controllable spend as non-cash
-- (ADR 0008).
SELECT
    oscar.file_id,
    oscar.row_number,
    oscar.account_code
FROM {{ ref('stg_oscar') }} AS oscar
INNER JOIN {{ ref('account_flags') }} AS flags
    ON oscar.account_code = flags.account_code
WHERE oscar.control_budget_l0 = 'DEPARTMENTAL EXPENDITURE LIMITS'
    AND oscar.economic_budget_code = 'RESOURCE'
    AND oscar.esa_group_code = 'ESA-P51'
    AND NOT flags.is_non_cash
