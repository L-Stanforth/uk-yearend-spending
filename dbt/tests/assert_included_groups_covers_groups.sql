-- Every departmental group in the OSCAR data has an included_groups row for that year.
SELECT DISTINCT
    oscar.fy,
    oscar.group_code
FROM {{ ref('stg_oscar') }} AS oscar
LEFT JOIN {{ ref('included_groups') }} AS included
    ON included.fy = oscar.fy
    AND included.group_code = oscar.group_code
WHERE included.fy IS NULL
