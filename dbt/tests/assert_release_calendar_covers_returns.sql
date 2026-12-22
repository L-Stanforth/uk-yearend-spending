-- T2: every (FY, return) in the OSCAR data has a release calendar row.
SELECT DISTINCT
    oscar.fy,
    oscar.return_no
FROM {{ ref('stg_oscar') }} AS oscar
LEFT JOIN {{ ref('release_calendar') }} AS calendar
    ON calendar.fy = oscar.fy
    AND calendar.return_no = oscar.return_no
WHERE oscar.version_kind = 'return'
    AND calendar.fy IS NULL
