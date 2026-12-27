-- Every label in the sections K24 reads has a pesa_department_map row, so a new or renamed department in a
-- later edition stops the build until it's mapped rather than leaving the reconciliation.
SELECT DISTINCT
    pesa.release,
    pesa.table_id,
    pesa.department
FROM {{ ref('stg_reference_pesa') }} AS pesa
INNER JOIN {{ ref('pesa_tables') }} AS pesa_table_map
    ON pesa.release = pesa_table_map.release
    AND pesa.table_id = pesa_table_map.table_id
    AND pesa.section = pesa_table_map.section
LEFT JOIN {{ ref('pesa_department_map') }} AS department_map
    ON pesa.department = department_map.pesa_department
WHERE department_map.pesa_department IS NULL
