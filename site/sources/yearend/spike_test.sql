WITH variants (variant, variant_order, variant_label) AS (
    VALUES
        ('headline', 1, 'Headline'),
        ('without_dhsc_and_dfe', 2, 'Without DHSC and DfE'),
        ('without_dft_2019_20', 3, 'Without DfT 2019-20'),
        ('final_return', 4, 'Final return instead of first-reported'),
        ('pay_excluding_esa_p2', 5, 'Pay excluding bought-in staff (ESA-P2)'),
        ('provision_utilisation_kept_in', 6, 'Utilisation of provisions kept in'),
        ('unclassified_income_excluded', 7, 'DEL income coded neither resource nor capital taken out')
)

SELECT
    spike.variant,
    COALESCE(variants.variant_order, 99) AS variant_order,
    COALESCE(variants.variant_label, spike.variant) AS variant_label,
    spike.group_code,
    spike.gate_year_count,
    spike.gate_years,
    spike.is_valid,
    spike.placebo_rank,
    spike.is_pass,
    spike.valid_department_count,
    spike.passing_department_count,
    spike.spike_test_outcome,
    spike.is_insufficient_data,
    spike.non_pay_march_index,
    spike.pay_march_index,
    spike.excess_apr,
    spike.excess_may,
    spike.excess_jun,
    spike.excess_jul,
    spike.excess_aug,
    spike.excess_sep,
    spike.excess_oct,
    spike.excess_nov,
    spike.excess_dec,
    spike.excess_jan,
    spike.excess_feb,
    spike.excess_mar
FROM READ_PARQUET('${release_dir}/warehouse__mart_spike_test.parquet') AS spike
LEFT JOIN variants USING (variant)
