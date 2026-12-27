-- Every departmental group (and, where the map splits a group, every PESA group within it) with DEL
-- outturn in the annual files maps to a PESA department, so no spend drops out of K24 unseen.
SELECT DISTINCT
    outturn.group_code,
    outturn.pesa_group_code
FROM {{ ref('int_oscar_annual_outturn') }} AS outturn
LEFT JOIN {{ ref('pesa_department_map') }} AS map
    ON outturn.group_code = map.group_code
    AND (map.oscar_pesa_group_code IS NULL OR outturn.pesa_group_code = map.oscar_pesa_group_code)
WHERE map.group_code IS NULL
