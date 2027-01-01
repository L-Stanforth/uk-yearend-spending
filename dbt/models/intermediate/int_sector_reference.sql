-- K19's reference names (ADR 0029): one row per normalised name and date range, with the recipient
-- sector the ONS guide or the GOV.UK organisations list gives it. The ONS guide wins where both name a
-- body, except where it has the body outside the public sector with no earlier classification and
-- GOV.UK lists it: the guide marks some closed bodies that way (Public Health England from October
-- 2021), and GOV.UK lists only government organisations. GOV.UK titles come before abbreviations.
WITH ons AS (
    SELECT
        name,
        name_norm,
        applies_from,
        is_disbanded,
        {{ ons_recipient_sector('ons_sector', 'name') }} AS recipient_sector,
        -- "Not in the Public Sector" before a live body's date means it didn't exist under that name
        -- (MHCLG, renamed from DLUHC in July 2024, was MHCLG in 2018-2021 too), not that it was private
        CASE
            WHEN is_disbanded OR previous_ons_sector <> 'Not in the Public Sector'
                THEN {{ ons_recipient_sector('previous_ons_sector', 'name') }}
        END AS previous_sector
    FROM {{ ref('stg_reference_pscg') }}
    WHERE name_norm <> ''
    -- Names that normalise alike: the body that still exists, then the latest classification
    QUALIFY ROW_NUMBER()
            OVER (PARTITION BY name_norm ORDER BY is_disbanded ASC, applies_from DESC NULLS LAST, name ASC)
        = 1
),

ons_ranges AS (
    -- A disbanded body keeps the sector it had while it existed
    SELECT
        name_norm,
        name,
        DATE '1900-01-01' AS valid_from,
        DATE '2099-12-31' AS valid_to,
        previous_sector AS recipient_sector
    FROM ons
    WHERE is_disbanded
    UNION ALL
    -- A reclassified body has its previous sector until the new one applies
    SELECT
        name_norm,
        name,
        DATE '1900-01-01' AS valid_from,
        (applies_from - 1)::DATE AS valid_to,
        previous_sector AS recipient_sector
    FROM ons
    WHERE NOT is_disbanded AND applies_from IS NOT NULL AND previous_sector <> recipient_sector
    UNION ALL
    SELECT
        name_norm,
        name,
        CASE
            WHEN applies_from IS NOT NULL AND previous_sector <> recipient_sector THEN applies_from
            ELSE DATE '1900-01-01'
        END AS valid_from,
        DATE '2099-12-31' AS valid_to,
        recipient_sector
    FROM ons
    WHERE NOT is_disbanded
),

ons_named AS (
    -- The names where the guide beats GOV.UK. GOV.UK wins for a body the guide has as private with no
    -- previous classification
    SELECT DISTINCT name_norm
    FROM ons_ranges
    WHERE
        recipient_sector IS NOT NULL
        AND name_norm NOT IN (
            SELECT ons.name_norm
            FROM ons
            WHERE ons.recipient_sector = 'private and third sector' AND ons.previous_sector IS NULL
        )
),

govuk AS (
    SELECT
        name_list.reference_norm,
        org.title AS reference_name,
        name_list.sector_source,
        CASE
            WHEN org.format = 'Public corporation' THEN 'other public sector'
            WHEN REGEXP_MATCHES(UPPER(org.title), '\bNHS\b|NATIONAL HEALTH SERVICE') THEN 'NHS'
            ELSE 'central government'
        END AS recipient_sector,
        name_list.priority
    FROM {{ ref('stg_govuk_org') }} AS org
    CROSS JOIN
        LATERAL (
            VALUES
                (org.title_norm, 'govuk organisations', 1),
                -- HMRC, DVLA: three letters or more, so a supplier called "AB" isn't a department
                (
                    CASE WHEN LENGTH(org.abbreviation_norm) >= 3 THEN org.abbreviation_norm END,
                    'govuk abbreviation',
                    2
                )
        ) AS name_list (reference_norm, sector_source, priority)
    WHERE name_list.reference_norm <> ''
    QUALIFY
        ROW_NUMBER() OVER (PARTITION BY name_list.reference_norm ORDER BY name_list.priority, org.title) = 1
)

SELECT
    name_norm AS reference_norm,
    name AS reference_name,
    valid_from,
    valid_to,
    recipient_sector,
    'ons guide' AS sector_source
FROM ons_ranges
WHERE
    recipient_sector IS NOT NULL
    AND (
        name_norm IN (SELECT ons_named.name_norm FROM ons_named)
        OR name_norm NOT IN (SELECT govuk.reference_norm FROM govuk)
    )
UNION ALL
SELECT
    reference_norm,
    reference_name,
    DATE '1900-01-01' AS valid_from,
    DATE '2099-12-31' AS valid_to,
    recipient_sector,
    sector_source
FROM govuk
WHERE reference_norm NOT IN (SELECT ons_named.name_norm FROM ons_named)
