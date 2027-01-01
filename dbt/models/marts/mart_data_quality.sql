-- K23 £25k coverage per named department × FY: months with a loaded £25k file ÷ months expected
-- (all 12), with the missing months listed. A nil return is a loaded file. A file covering several
-- months (Home Office's arm's-length bodies publish by calendar year) covers each of them. A month
-- spend25k_known_gaps lists as missing payments isn't covered, whatever files it has (ADR 0034).
-- K25 classification coverage: the share of £25k value (counted either way) with a normalised supplier
-- and a K19 recipient sector other than unclassified. K26 is in mart_supplier_review, K29 in
-- mart_revisions.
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
    SELECT
        group_code,
        UNNEST(GENERATE_SERIES(period_start, period_end, INTERVAL 1 MONTH))::DATE AS spend_month
    FROM {{ ref('stg_spend_file') }}
    EXCEPT
    SELECT
        group_code,
        spend_month
    FROM {{ ref('spend25k_known_gaps') }}
    WHERE missing = 'payments'
),

classified AS (
    SELECT
        group_code,
        fy,
        SUM(ABS(amount_gbp)) AS value_gbp,
        SUM(ABS(amount_gbp)) FILTER (WHERE supplier_norm <> '' AND recipient_sector <> 'unclassified')
            AS value_classified_gbp
    FROM {{ ref('int_spend_line_sector') }}
    GROUP BY group_code, fy
),

coverage AS (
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
)

SELECT
    coverage.group_code,
    coverage.fy,
    coverage.months_expected,
    coverage.months_covered,
    coverage.k23_coverage,
    coverage.months_missing,
    classified.value_gbp AS spend_value_gbp,
    COALESCE(classified.value_classified_gbp, 0) AS classified_value_gbp,
    COALESCE(classified.value_classified_gbp, 0) / NULLIF(classified.value_gbp, 0) AS k25_classified_share
FROM coverage
LEFT JOIN classified
    ON
    coverage.group_code = classified.group_code
    AND coverage.fy = classified.fy
