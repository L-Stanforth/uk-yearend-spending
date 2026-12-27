-- K35 (doc 03 section 4): OSCAR group RDEL pay against the staff costs in the departmental group's
-- annual report and accounts, per department and FY in pay_accounts_check. Pay is the RDEL part of
-- controllable spend with PESA economic group STAFF COSTS (doc 03), over the whole year: the final
-- return's months 1 to 12 and its Period 0, as the accounts include year-end adjustments.
-- A year with a final return takes it from int_oscar_status_resolved, so it's on that year's own
-- boundaries; a year without one (2023-24 has no in-year file) takes the OSCAR II annual file, which
-- is on the release's current boundaries. Both apply the ADR 0005 status rule, as controllable spend
-- does. Within tolerance means within ±10% of the accounts' figure (ADR 0006).
WITH seeded_years AS (
    SELECT DISTINCT fy
    FROM {{ ref('pay_accounts_check') }}
),

final_return AS (
    SELECT
        resolved.fy,
        resolved.group_code,
        resolved.control_budget,
        resolved.account_code,
        resolved.amount_gbp
    FROM {{ ref('int_oscar_status_resolved') }} AS resolved
    INNER JOIN {{ ref('release_calendar') }} AS calendar
        ON resolved.fy = calendar.fy
        AND resolved.return_no = calendar.return_no
    WHERE calendar.is_final
        AND resolved.fy IN (SELECT seeded_years.fy FROM seeded_years)
),

annual AS (
    SELECT
        fy,
        group_code,
        -- As stg_oscar names control budgets
        CASE
            WHEN control_budget_l1 = 'DEL' AND economic_budget_code = 'CAPITAL' THEN 'CDEL'
            WHEN control_budget_l1 = 'DEL' THEN 'RDEL'
            ELSE control_budget_l1
        END AS control_budget,
        account_code,
        amount_gbp
    FROM {{ ref('stg_oscar_annual') }}
    WHERE fy IN (SELECT seeded_years.fy FROM seeded_years)
        AND fy NOT IN (SELECT final_return.fy FROM final_return)
    QUALIFY
        status_code IN ('CONFIRMED', 'LOCKED')
        OR NOT BOOL_OR(status_code IN ('CONFIRMED', 'LOCKED')) OVER (
            PARTITION BY {{ oscar_status_key() }}
        )
),

oscar AS (
    SELECT
        oscar_rows.fy,
        oscar_rows.group_code,
        ANY_VALUE(oscar_rows.oscar_source) AS oscar_source,
        COALESCE(SUM(oscar_rows.amount_gbp) FILTER (
            WHERE (
                oscar_rows.control_budget = 'RDEL'
                AND NOT flags.is_non_cash
                AND NOT flags.is_provision_utilisation
            )
        ), 0) AS oscar_rdel_pay_gbp,
        COALESCE(SUM(oscar_rows.amount_gbp) FILTER (
            WHERE oscar_rows.control_budget IN ('RDEL', 'AME')
        ), 0) AS oscar_rdel_ame_pay_gbp
    FROM (
        SELECT
            fy,
            group_code,
            control_budget,
            account_code,
            amount_gbp,
            'final return' AS oscar_source
        FROM final_return
        UNION ALL
        SELECT
            fy,
            group_code,
            control_budget,
            account_code,
            amount_gbp,
            'annual file' AS oscar_source
        FROM annual
    ) AS oscar_rows
    INNER JOIN {{ ref('account_flags') }} AS flags
        ON oscar_rows.account_code = flags.account_code
    WHERE flags.is_pay
    GROUP BY
        oscar_rows.fy,
        oscar_rows.group_code
)

SELECT
    pay_accounts.group_code,
    pay_accounts.department,
    pay_accounts.fy,
    oscar.oscar_source,
    oscar.oscar_rdel_pay_gbp,
    pay_accounts.staff_costs_gbp AS accounts_staff_costs_gbp,
    oscar.oscar_rdel_pay_gbp / NULLIF(pay_accounts.staff_costs_gbp, 0) AS k35_ratio,
    -- Compared without dividing, so a ratio of exactly 0.9 or 1.1 is inside
    ABS(oscar.oscar_rdel_pay_gbp - pay_accounts.staff_costs_gbp) <= 0.10 * ABS(pay_accounts.staff_costs_gbp)
        AS is_within_tolerance,
    oscar.oscar_rdel_ame_pay_gbp,
    pay_accounts.expected_difference,
    pay_accounts.figure_as_printed,
    pay_accounts.unit,
    pay_accounts.source_title,
    pay_accounts.url,
    pay_accounts.pdf_page,
    pay_accounts.printed_page
FROM {{ ref('pay_accounts_check') }} AS pay_accounts
LEFT JOIN oscar
    ON pay_accounts.group_code = oscar.group_code
    AND pay_accounts.fy = oscar.fy
