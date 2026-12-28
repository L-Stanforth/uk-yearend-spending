-- One row per organisation in the selected edition of the ONS public sector classification guide
-- (K19), with its normalised name and its classification dates as dates.
SELECT
    pscg.file_id,
    pscg.row_number,
    pscg.name,
    {{ normalise_supplier_name('pscg.name') }} AS name_norm,
    TRIM(pscg.sector_classification) AS ons_sector,
    TRIM(pscg.previous_sector_classification) AS previous_ons_sector,
    -- Stored as Excel serial numbers; some are blank
    DATE '1899-12-30'
    + TRY_CAST(TRY_CAST(pscg.classification_applies_from AS DOUBLE) AS INTEGER) AS applies_from,
    -- The guide marks a body that no longer exists "Not in the Public Sector"
    pscg.esa_2010_code ILIKE '%disbanded%' OR pscg.esa_2010_code ILIKE '%deleted%' AS is_disbanded
FROM {{ source('bronze', 'reference_pscg_raw') }} AS pscg
INNER JOIN {{ source('bronze', 'source_file') }} AS manifest
    ON pscg.file_id = manifest.file_id
INNER JOIN {{ source('source_list', 'reference_pscg') }} AS source_list
    ON manifest.source_url = source_list.url
WHERE source_list.is_selected
