-- A year with no first return with March as an actual (2021-22 in OSCAR I has no R12, ADR
-- 0010) has no first-reported figures: they must be null, never zero.
WITH years_with_first_reported AS (
    SELECT DISTINCT oscar.fy
    FROM {{ ref('stg_oscar') }} AS oscar
    INNER JOIN {{ ref('release_calendar') }} AS calendar
        ON oscar.fy = calendar.fy
        AND oscar.return_no = calendar.return_no
    WHERE calendar.is_first_march_actual
)

SELECT
    group_code,
    fy,
    control_budget,
    cost_type
FROM {{ ref('mart_phasing') }}
WHERE fy NOT IN (SELECT years_with_first_reported.fy FROM years_with_first_reported)
    AND (
        mar_first_reported_gbp IS NOT NULL
        OR run_rate_first_reported_gbp IS NOT NULL
        OR march_index_first_reported IS NOT NULL
        OR march_revision_gbp IS NOT NULL
        OR march_revision_share IS NOT NULL
        OR non_pay_specific_march_excess_first_reported IS NOT NULL
    )
