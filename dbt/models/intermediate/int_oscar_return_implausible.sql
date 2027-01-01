-- One row per departmental group, FY, forecast return (R0 to R11) and control total (RDEL, CDEL).
-- Implausible-return rule (ADR 0022): a return's full-year total (months 1 to 12) that is more than
-- 10 times, or under a tenth of, both returns it's compared with is a data-entry error, and the
-- forecast is null for that return and control total. It's compared with the previous and next
-- returns that survive the null rule; at either end of the year, with the two nearest on the side
-- that exists, so a spike doesn't also flag its neighbour. The rule needs at least £100m among the
-- totals compared, so small bodies' swings aren't flagged. It never compares against outturn, so
-- real forecast misses stay in. A surviving return with no rows for a control total counts as zero,
-- as K14 counts it (ADR 0037).
WITH return_rows AS (
    SELECT
        group_code,
        fy,
        return_no,
        control_budget,
        SUM(amount_gbp) AS amount_gbp
    FROM {{ ref('int_oscar_status_resolved') }}
    WHERE version_kind = 'return'
        AND control_budget IN ('RDEL', 'CDEL')
        AND fiscal_month BETWEEN 1 AND 12
    GROUP BY
        group_code,
        fy,
        return_no,
        control_budget
),

-- Every control total a group reported in any return that year
slices AS (
    SELECT DISTINCT
        group_code,
        fy,
        control_budget
    FROM return_rows
),

totals AS (
    SELECT
        slices.group_code,
        slices.fy,
        dept.return_no,
        slices.control_budget,
        COALESCE(return_rows.amount_gbp, 0) AS full_year_gbp
    FROM slices
    INNER JOIN {{ ref('int_oscar_return_dept') }} AS dept
        ON slices.group_code = dept.group_code
        AND slices.fy = dept.fy
    LEFT JOIN return_rows
        ON slices.group_code = return_rows.group_code
        AND slices.fy = return_rows.fy
        AND dept.return_no = return_rows.return_no
        AND slices.control_budget = return_rows.control_budget
    WHERE NOT dept.is_null_return
        -- In-year returns only: the final return (R13) is outturn
        AND dept.return_no <= 12
),

neighbours AS (
    SELECT
        group_code,
        fy,
        return_no,
        control_budget,
        full_year_gbp,
        LAG(full_year_gbp) OVER by_return AS previous_gbp,
        LAG(full_year_gbp, 2) OVER by_return AS second_previous_gbp,
        LEAD(full_year_gbp) OVER by_return AS next_gbp,
        LEAD(full_year_gbp, 2) OVER by_return AS second_next_gbp
    FROM totals
    WINDOW by_return AS (PARTITION BY group_code, fy, control_budget ORDER BY return_no)
),

compared AS (
    SELECT
        group_code,
        fy,
        return_no,
        control_budget,
        full_year_gbp,
        COALESCE(previous_gbp, next_gbp) AS first_compared_gbp,
        CASE
            WHEN previous_gbp IS NOT NULL AND next_gbp IS NOT NULL THEN next_gbp
            WHEN previous_gbp IS NULL THEN second_next_gbp
            ELSE second_previous_gbp
        END AS second_compared_gbp
    FROM neighbours
),

-- Written without division so a zero total compares cleanly: zero against zero is in band
banded AS (
    SELECT
        group_code,
        fy,
        return_no,
        control_budget,
        full_year_gbp,
        first_compared_gbp,
        second_compared_gbp,
        ABS(full_year_gbp) > 10 * ABS(first_compared_gbp)
        OR 10 * ABS(full_year_gbp) < ABS(first_compared_gbp) AS is_off_first,
        ABS(full_year_gbp) > 10 * ABS(second_compared_gbp)
        OR 10 * ABS(full_year_gbp) < ABS(second_compared_gbp) AS is_off_second
    FROM compared
)

SELECT
    group_code,
    fy,
    return_no,
    control_budget,
    full_year_gbp,
    first_compared_gbp,
    second_compared_gbp,
    COALESCE(
        is_off_first
        AND COALESCE(is_off_second, TRUE)
        AND GREATEST(
            ABS(full_year_gbp), ABS(first_compared_gbp), ABS(COALESCE(second_compared_gbp, 0))
        ) >= 100000000,
        FALSE
    ) AS is_implausible
FROM banded
WHERE return_no <= 11
