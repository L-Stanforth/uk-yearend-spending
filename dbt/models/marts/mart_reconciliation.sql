-- K24 (doc 03 section 4): latest-release OSCAR outturn against HM Treasury's published outturn, per PESA
-- department, FY and control total, both on current boundaries, for each edition in pesa_tables.
-- Within tolerance means within ±1% of the published figure or £50m, whichever is larger (ADR 0003
-- C4). Only years with an OSCAR annual file are compared; within those, a side with no figure counts
-- as zero, so a department missing from OSCAR shows as a breach.
WITH pesa AS (
    SELECT
        pesa_table_map.release,
        pesa_table_map.control_budget,
        pesa.department,
        pesa.fy,
        pesa.value_gbp
    FROM {{ ref('stg_reference_pesa') }} AS pesa
    INNER JOIN {{ ref('pesa_tables') }} AS pesa_table_map
        ON pesa.release = pesa_table_map.release
        AND pesa.table_id = pesa_table_map.table_id
        AND pesa.section = pesa_table_map.section
    WHERE pesa.fy_status = 'outturn'
),

mapped AS (
    SELECT
        pesa_department AS department,
        group_code,
        oscar_pesa_group_code
    FROM {{ ref('pesa_department_map') }}
    WHERE group_code IS NOT NULL
),

oscar AS (
    SELECT
        mapped.department,
        outturn.fy,
        outturn.control_budget,
        SUM(outturn.amount_gbp) AS amount_gbp,
        SUM(outturn.amount_unconfirmed_gbp) AS amount_unconfirmed_gbp
    FROM {{ ref('int_oscar_annual_outturn') }} AS outturn
    INNER JOIN mapped
        ON outturn.group_code = mapped.group_code
        AND (mapped.oscar_pesa_group_code IS NULL OR outturn.pesa_group_code = mapped.oscar_pesa_group_code)
    GROUP BY ALL
),

publications AS (
    SELECT DISTINCT
        release,
        publication,
        is_headline
    FROM {{ ref('pesa_tables') }}
),

comparisons AS (
    SELECT
        release,
        department,
        fy,
        control_budget
    FROM pesa
    WHERE department IN (SELECT mapped.department FROM mapped)
    UNION
    SELECT
        publications.release,
        oscar.department,
        oscar.fy,
        oscar.control_budget
    FROM oscar
    CROSS JOIN publications
),

named_10 AS (
    SELECT DISTINCT group_code
    FROM {{ ref('included_groups') }}
    WHERE is_named_10
),

departments AS (
    SELECT
        mapped.department,
        STRING_AGG(DISTINCT mapped.group_code, '|' ORDER BY mapped.group_code) AS group_codes,
        BOOL_OR(named_10.group_code IS NOT NULL) AS is_named_10
    FROM mapped
    LEFT JOIN named_10
        ON mapped.group_code = named_10.group_code
    GROUP BY mapped.department
),

compared AS (
    SELECT
        comparisons.release,
        publications.publication,
        publications.is_headline,
        comparisons.department,
        departments.group_codes,
        departments.is_named_10,
        comparisons.fy,
        comparisons.control_budget,
        COALESCE(oscar.amount_gbp, 0) AS oscar_gbp,
        COALESCE(oscar.amount_unconfirmed_gbp, 0) AS oscar_unconfirmed_gbp,
        COALESCE(pesa.value_gbp, 0) AS pesa_gbp,
        GREATEST(50000000, 0.01 * ABS(COALESCE(pesa.value_gbp, 0))) AS tolerance_gbp
    FROM comparisons
    INNER JOIN publications
        ON comparisons.release = publications.release
    INNER JOIN departments
        ON comparisons.department = departments.department
    LEFT JOIN pesa
        ON comparisons.release = pesa.release
        AND comparisons.department = pesa.department
        AND comparisons.fy = pesa.fy
        AND comparisons.control_budget = pesa.control_budget
    LEFT JOIN oscar
        ON comparisons.department = oscar.department
        AND comparisons.fy = oscar.fy
        AND comparisons.control_budget = oscar.control_budget
    WHERE comparisons.fy IN (SELECT annual.fy FROM {{ ref('int_oscar_annual_outturn') }} AS annual)
)

SELECT
    compared.release,
    compared.publication,
    compared.is_headline,
    compared.department,
    compared.group_codes,
    compared.is_named_10,
    compared.fy,
    compared.control_budget,
    compared.oscar_gbp,
    compared.oscar_unconfirmed_gbp,
    compared.pesa_gbp,
    compared.oscar_gbp - compared.pesa_gbp AS difference_gbp,
    CASE
        WHEN compared.pesa_gbp <> 0
            THEN 100 * (compared.oscar_gbp - compared.pesa_gbp) / ABS(compared.pesa_gbp)
    END AS difference_pct,
    compared.tolerance_gbp,
    ABS(compared.oscar_gbp - compared.pesa_gbp) <= compared.tolerance_gbp AS is_within_tolerance,
    known.explanation AS known_difference
FROM compared
LEFT JOIN {{ ref('k24_known_differences') }} AS known
    ON compared.department = known.department
    AND compared.fy = known.fy
    AND compared.control_budget = known.control_budget
