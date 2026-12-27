-- One row per departmental group, control total, plan year, version and record type, from the
-- selected OSCAR I extract (ADR 0010), so plan and outturn share the same boundaries. Plans are
-- taken as at Supplementary Estimates (ADR 0021); outturn is R13 across every period, Period 0
-- included. Control totals as HM Treasury publishes them: RDEL is the RESOURCE rows and CDEL the
-- CAPITAL rows; is_depreciation_ringfence marks the RINGFENCED part of RDEL, which K09's RDEL
-- excluding depreciation leaves out. DEL rows coded neither are left out, as published control
-- totals leave them out (ADR 0015). Groups whose outturn the extract records under another group
-- are moved to it by budget_group_map, so plan and outturn meet. Additive across groups; never add
-- plan and outturn.
WITH oscar AS (
    SELECT
        COALESCE(group_map.budget_group_code, resolved.group_code) AS group_code,
        resolved.fy,
        resolved.control_budget,
        resolved.version_kind,
        resolved.type_code,
        COALESCE(resolved.economic_ringfence_code = 'RINGFENCED', FALSE) AS is_depreciation_ringfence,
        CAST(resolved.effective_at AS DATE) AS effective_on,
        MAKE_DATE(CAST(LEFT(resolved.fy, 4) AS INTEGER), 4, 1) AS fy_start_on,
        resolved.amount_gbp
    FROM {{ ref('int_oscar_status_resolved') }} AS resolved
    INNER JOIN {{ ref('supplementary_estimates') }} AS estimates
        ON resolved.fy = estimates.fy
    LEFT JOIN {{ ref('budget_group_map') }} AS group_map
        ON resolved.fy = group_map.fy
        AND resolved.group_code = group_map.group_code
    WHERE resolved.source_era = 'oscar1'
        AND resolved.control_budget IN ('RDEL', 'CDEL')
        AND resolved.economic_budget_code IN ('RESOURCE', 'CAPITAL')
        AND (
            (resolved.version_kind = 'plan' AND CAST(resolved.effective_at AS DATE) <= estimates.published_on)
            OR (resolved.version_kind = 'return' AND resolved.return_no = 13)
        )
)

SELECT
    group_code,
    fy,
    control_budget,
    CASE version_kind WHEN 'plan' THEN 'plan' ELSE 'outturn' END AS budget_version,
    -- Carry-forward records dated before the year starts bring last year's underspend in; those
    -- dated in the year surrender this year's underspend to the next (K13)
    CASE
        WHEN version_kind = 'return' THEN 'outturn'
        WHEN type_code = 'TYPE_BUDEX' AND effective_on < fy_start_on THEN 'carry_forward_in'
        WHEN type_code = 'TYPE_BUDEX' THEN 'carry_forward_taken'
        ELSE 'budget'
    END AS record_type,
    is_depreciation_ringfence,
    'oscar1' AS data_source,
    SUM(amount_gbp) AS amount_gbp
FROM oscar
GROUP BY
    group_code,
    fy,
    control_budget,
    budget_version,
    record_type,
    is_depreciation_ringfence
