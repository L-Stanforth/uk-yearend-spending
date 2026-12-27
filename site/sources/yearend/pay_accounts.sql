SELECT
    group_code,
    department,
    fy,
    oscar_source,
    oscar_rdel_pay_gbp::DOUBLE / 1e6 AS oscar_rdel_pay_m,
    accounts_staff_costs_gbp::DOUBLE / 1e6 AS accounts_staff_costs_m,
    k35_ratio,
    is_within_tolerance,
    expected_difference,
    figure_as_printed,
    unit,
    source_title,
    url,
    pdf_page,
    printed_page
FROM READ_PARQUET('${release_dir}/warehouse__mart_pay_accounts.parquet')
