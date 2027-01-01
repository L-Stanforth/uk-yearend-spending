-- One row per organisation in the GOV.UK organisations snapshot (K19), closed bodies included, with
-- its normalised name and abbreviation.
SELECT
    file_id,
    row_number,
    slug,
    title,
    {{ normalise_supplier_name('title') }} AS title_norm,
    format,
    abbreviation,
    {{ normalise_supplier_name('abbreviation') }} AS abbreviation_norm,
    govuk_status,
    superseding_organisations
FROM {{ source('bronze', 'reference_govuk_org_raw') }}
