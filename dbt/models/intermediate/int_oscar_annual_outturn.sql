-- Latest-release outturn per departmental group, OSCAR PESA group, FY and control total, from the OSCAR II
-- annual files. Control totals are built as HM Treasury publishes them (K24, ADR 0015), which differs
-- from controllable spend in three ways:
-- RDEL is every DEL row coded RESOURCE, across ringfences. This release already moves ringfenced
-- depreciation and impairments out of DEL into AME (its TYPE_BRC rows), and PESA now shows Resource DEL
-- as one total, so nothing more is taken out.
-- DEL rows coded neither resource nor capital (Home Office visa income) are left out: PSS has the Home
-- Office within £1m without them and £2bn to £5bn short with them, although controllable spend
-- counts them (ADR 0005 rule 6).
-- Only Confirmed and Locked rows count. Submitted or Closed rows with no Confirmed or Locked row for
-- their key are left out, as published outturn leaves them out, and shown in amount_unconfirmed_gbp.
WITH resolved AS (
    SELECT
        fy,
        group_code,
        pesa_group_code,
        economic_budget_code,
        status_code,
        amount_gbp
    FROM {{ ref('stg_oscar_annual') }}
    WHERE control_budget_l1 = 'DEL'
    QUALIFY
        status_code IN ('CONFIRMED', 'LOCKED')
        OR NOT BOOL_OR(status_code IN ('CONFIRMED', 'LOCKED')) OVER (
            PARTITION BY {{ oscar_status_key() }}
        )
)

SELECT
    fy,
    group_code,
    pesa_group_code,
    CASE economic_budget_code WHEN 'RESOURCE' THEN 'RDEL' WHEN 'CAPITAL' THEN 'CDEL' END AS control_budget,
    COALESCE(SUM(amount_gbp) FILTER (WHERE status_code IN ('CONFIRMED', 'LOCKED')), 0) AS amount_gbp,
    COALESCE(SUM(amount_gbp) FILTER (WHERE status_code NOT IN ('CONFIRMED', 'LOCKED')), 0)
        AS amount_unconfirmed_gbp
FROM resolved
WHERE economic_budget_code IN ('RESOURCE', 'CAPITAL')
GROUP BY ALL
