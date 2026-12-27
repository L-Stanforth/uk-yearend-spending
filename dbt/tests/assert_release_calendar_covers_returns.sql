-- T2: every (FY, return) in the OSCAR data has a release calendar row.
SELECT DISTINCT
    oscar.fy,
    oscar.return_no
FROM {{ ref('stg_oscar') }} AS oscar
LEFT JOIN {{ ref('release_calendar') }} AS calendar
    ON oscar.fy = calendar.fy
    AND oscar.return_no = calendar.return_no
WHERE oscar.version_kind = 'return'
    AND calendar.fy IS NULL
