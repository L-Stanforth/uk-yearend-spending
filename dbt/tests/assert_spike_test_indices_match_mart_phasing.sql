-- int_spike_test_department_year repeats mart_phasing's index rules (ADR 0006 section 1, ADR 0012)
-- on each variant's values. On the headline its indices must equal K31b and K32b, and on the
-- final-return variant K31 and K32; its COVID and arrears exclusions must match the flags; and
-- every named department-year must be there.
WITH phasing AS (
    SELECT
        phasing.group_code,
        phasing.fy,
        BOOL_OR(phasing.is_covid_regime) AS is_covid_regime,
        BOOL_OR(phasing.is_arrears) AS is_arrears,
        MAX(phasing.march_index_first_reported) FILTER (WHERE phasing.cost_type = 'pay')
            AS headline_pay_index,
        MAX(phasing.march_index_first_reported) FILTER (WHERE phasing.cost_type = 'non-pay')
            AS headline_non_pay_index,
        MAX(phasing.march_index) FILTER (WHERE phasing.cost_type = 'pay') AS final_return_pay_index,
        MAX(phasing.march_index) FILTER (WHERE phasing.cost_type = 'non-pay') AS final_return_non_pay_index
    FROM {{ ref('mart_phasing') }} AS phasing
    WHERE phasing.control_budget = 'RDEL'
        AND phasing.is_named_10
    GROUP BY
        phasing.group_code,
        phasing.fy
),

compared AS (
    SELECT
        variants.variant,
        phasing.group_code,
        phasing.fy,
        spike.group_code IS NOT NULL AS is_in_spike_test,
        spike.pay_march_index,
        spike.non_pay_march_index,
        CASE
            WHEN variants.variant = 'headline' THEN phasing.headline_pay_index
            ELSE phasing.final_return_pay_index
        END AS expected_pay_index,
        CASE
            WHEN variants.variant = 'headline' THEN phasing.headline_non_pay_index
            ELSE phasing.final_return_non_pay_index
        END AS expected_non_pay_index,
        COALESCE(spike.gate_exclusion_reason = 'COVID regime', FALSE) AS is_covid_excluded,
        COALESCE(spike.gate_exclusion_reason = 'arrears', FALSE) AS is_arrears_excluded,
        phasing.is_covid_regime,
        phasing.is_arrears
    FROM phasing
    CROSS JOIN (VALUES ('headline'), ('final_return')) AS variants (variant)
    LEFT JOIN {{ ref('int_spike_test_department_year') }} AS spike
        ON variants.variant = spike.variant
        AND phasing.group_code = spike.group_code
        AND phasing.fy = spike.fy
)

SELECT
    variant,
    group_code,
    fy,
    pay_march_index,
    expected_pay_index,
    non_pay_march_index,
    expected_non_pay_index
FROM compared
WHERE NOT is_in_spike_test
    OR (pay_march_index IS NULL) <> (expected_pay_index IS NULL)
    OR ABS(pay_march_index - expected_pay_index) > 1e-9
    OR (non_pay_march_index IS NULL) <> (expected_non_pay_index IS NULL)
    OR ABS(non_pay_march_index - expected_non_pay_index) > 1e-9
    OR is_covid_excluded <> is_covid_regime
    OR is_arrears_excluded <> (is_arrears AND NOT is_covid_regime)
