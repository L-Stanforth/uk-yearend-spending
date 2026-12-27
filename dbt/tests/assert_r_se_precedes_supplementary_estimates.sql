-- ADR 0021: r_SE is the last return submitted before the Supplementary Estimates cut-off. The
-- cut-off is the latest carry-forward (TYPE_BUDEX) plan record on or before publication. Checked
-- in years whose returns carry effective dates; a return's date is its rows' median.
WITH cutoff AS (
    SELECT
        plan_records.fy,
        MAX(plan_records.effective_at) AS cutoff_effective_at
    FROM {{ ref('int_oscar_status_resolved') }} AS plan_records
    INNER JOIN {{ ref('supplementary_estimates') }} AS estimates
        ON plan_records.fy = estimates.fy
    WHERE plan_records.version_kind = 'plan'
        AND plan_records.type_code = 'TYPE_BUDEX'
        AND CAST(plan_records.effective_at AS DATE) <= estimates.published_on
    GROUP BY plan_records.fy
),

submitted AS (
    SELECT
        fy,
        return_no,
        QUANTILE_DISC(effective_at, 0.5) AS submitted_at
    FROM {{ ref('int_oscar_status_resolved') }}
    WHERE version_kind = 'return'
        AND effective_at IS NOT NULL
    GROUP BY fy, return_no
),

r_se AS (
    SELECT
        fy,
        return_no
    FROM {{ ref('release_calendar') }}
    WHERE is_r_se
)

SELECT
    fy,
    'not one r_SE in the calendar' AS problem
FROM {{ ref('release_calendar') }}
GROUP BY fy
HAVING COUNT(*) FILTER (WHERE is_r_se) <> 1

UNION ALL

SELECT
    cutoff.fy,
    'r_SE is not the last return before the cut-off' AS problem
FROM cutoff
INNER JOIN r_se
    ON cutoff.fy = r_se.fy
INNER JOIN submitted AS this_return
    ON r_se.fy = this_return.fy
    AND r_se.return_no = this_return.return_no
LEFT JOIN submitted AS next_return
    ON r_se.fy = next_return.fy
    AND r_se.return_no + 1 = next_return.return_no
WHERE this_return.submitted_at >= cutoff.cutoff_effective_at
    OR next_return.submitted_at < cutoff.cutoff_effective_at
