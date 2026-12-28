-- One map_source_org row per department, entity, page and date, so a line maps once
SELECT
    earlier.group_code,
    earlier.entity,
    earlier.page,
    earlier.valid_from,
    later.valid_from AS overlapping_from
FROM {{ ref('map_source_org') }} AS earlier
INNER JOIN {{ ref('map_source_org') }} AS later
    ON
    earlier.group_code = later.group_code
    AND COALESCE(earlier.entity, '') = COALESCE(later.entity, '')
    AND COALESCE(earlier.page, '') = COALESCE(later.page, '')
    AND earlier.valid_from < later.valid_from
    AND earlier.valid_to >= later.valid_from
UNION ALL
SELECT
    group_code,
    entity,
    page,
    valid_from,
    NULL AS overlapping_from
FROM {{ ref('map_source_org') }}
GROUP BY group_code, entity, page, valid_from
HAVING COUNT(*) > 1
