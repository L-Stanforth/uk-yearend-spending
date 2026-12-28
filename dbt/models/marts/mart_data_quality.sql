-- K23 £25k coverage per named department × FY: months with a loaded £25k file ÷ months expected
-- (all 12), with the missing months listed. A nil return is a loaded file. A file covering several
-- months (Home Office's arm's-length bodies publish by calendar year) covers each of them.
-- K25, K26 and K29 join this mart in later chunks.
WITH named AS (
    SELECT DISTINCT group_code
    FROM {{ ref('included_groups') }}
    WHERE is_named_10
),

expected AS (
    -- included_groups has no 2023-24 rows (OSCAR wasn't published) but the £25k files were
    SELECT
        named.group_code,
        PRINTF('%d-%02d', years.year_start, (years.year_start + 1) % 100) AS fy,
        (MAKE_DATE(years.year_start, 4, 1) + TO_MONTHS(months.month_offset))::DATE AS spend_month
    FROM named
    CROSS JOIN RANGE(2016, 2026) AS years (year_start)
    CROSS JOIN RANGE(0, 12) AS months (month_offset)
),

covered AS (
    SELECT DISTINCT
        group_code,
        UNNEST(GENERATE_SERIES(period_start, period_end, INTERVAL 1 MONTH))::DATE AS spend_month
    FROM {{ ref('stg_spend_file') }}
)

SELECT
    expected.group_code,
    expected.fy,
    COUNT(*) AS months_expected,
    COUNT(covered.spend_month) AS months_covered,
    COUNT(covered.spend_month) / COUNT(*) AS k23_coverage,
    STRING_AGG(STRFTIME(expected.spend_month, '%Y-%m'), ', ' ORDER BY expected.spend_month)
    FILTER (WHERE covered.spend_month IS NULL) AS months_missing
FROM expected
LEFT JOIN covered
    ON
    expected.group_code = covered.group_code
    AND expected.spend_month = covered.spend_month
GROUP BY expected.group_code, expected.fy
