-- OSCAR II gives names in capitals with " (GROUP)"; keep the OSCAR I spelling when it's the same department, so a renamed group keeps its new name
WITH names AS (
    SELECT
        group_code,
        fy,
        group_name,
        is_named_10,
        group_name <> UPPER(group_name) AS is_mixed_case
    FROM READ_PARQUET('${release_dir}/warehouse__included_groups.parquet')
    WHERE is_included
),

mixed_case AS (
    SELECT
        group_code,
        UPPER(group_name) || ' (GROUP)' AS shouted_name,
        MAX(group_name) AS group_name
    FROM names
    WHERE is_mixed_case
    GROUP BY ALL
)

SELECT
    names.group_code,
    names.fy,
    names.is_named_10,
    CASE
        WHEN names.is_mixed_case THEN names.group_name
        ELSE COALESCE(mixed_case.group_name, REPLACE(names.group_name, ' (GROUP)', ''))
    END AS department
FROM names
LEFT JOIN mixed_case
    ON names.group_code = mixed_case.group_code
    AND names.group_name = mixed_case.shouted_name
