-- Every label in the sections K24 reads has a pesa_department_map row, so a new or renamed department in a
-- later edition stops the build until it's mapped rather than leaving the reconciliation.
SELECT DISTINCT
    pesa.release,
    pesa.table_id,
    pesa.department
FROM {{ ref('stg_reference_pesa') }} AS pesa
INNER JOIN {{ ref('pesa_tables') }} AS tables
    ON pesa.release = tables.release
    AND pesa.table_id = tables.table_id
    AND pesa.section = tables.section
LEFT JOIN {{ ref('pesa_department_map') }} AS map
    ON pesa.department = map.pesa_department
WHERE map.pesa_department IS NULL
