-- One row per supplier spelling on a £25k spend line (K19): its normalised name, and whether the name
-- as published has a company or organisation form (the cascade's last step) or a company's legal form
-- (its college rule). Never published.
SELECT
    supplier,
    {{ normalise_supplier_name('supplier') }} AS supplier_norm,
    REGEXP_MATCHES(
        UPPER(supplier),
        '\b(LTD|LIMITED|PLC|LLP|LP|INC|LLC|GMBH|AG|SA|BV|NV|SARL|SAS|SPA|PTY|CIC|CIO|CORP|CORPORATION'
        || '|JOINT VENTURE|JV|UNIVERSITY|CHARITY|ASSOCIATION|SOCIETY|FOUNDATION|PARTNERSHIP|PARTNERS'
        || '|ASSOCIATES|SERVICES|SOLUTIONS|CONSULTING|CONSULTANCY|HOLDINGS|TECHNOLOGIES|TECHNOLOGY'
        || '|SYSTEMS|ENGINEERING|CONSTRUCTION|HOUSING|TRUST|BANK)\b'
    ) AS has_company_form,
    REGEXP_MATCHES(UPPER(supplier), '\b(LTD|LIMITED|PLC|LLP|CIC|INC)\b') AS has_legal_form
FROM (
    SELECT DISTINCT COALESCE(supplier, '') AS supplier
    FROM {{ ref('int_spend_line') }}
    WHERE line_status = 'line'
) AS spellings
