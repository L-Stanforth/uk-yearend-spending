-- K19 recipient sector (doc 03, ADR 0029): one row per normalised supplier and date range, covering
-- 1900 to 2099 without gaps, from the first cascade step that names it. Never published.
--   1 reviewed     supplier_sector_review, the hand-checked top suppliers
--   2 placeholder  a blank, "Various" or redacted name: unclassified
--   3 reference    the ONS guide or GOV.UK organisations, on the exact name
--   4 name rule    a class the ONS guide lists en bloc: NHS trusts, ICBs, councils, academies,
--                  colleges, universities
--   5 prefix       the longest public-sector reference name the supplier starts with
--   6 type         DHSC's published supplier type
--   7 company      a company or organisation form: private and third sector
--   8 unmatched    unclassified
WITH spellings AS (
    SELECT
        supplier_norm,
        BOOL_OR(has_company_form) AS has_company_form,
        COALESCE(BOOL_AND(has_legal_form), FALSE) AS is_always_company,
        COALESCE(BOOL_OR(has_legal_form), FALSE) AS is_ever_company
    FROM {{ ref('int_supplier_match') }}
    GROUP BY supplier_norm
),

published_type AS (
    -- Only DHSC publishes a supplier type; its most common one per supplier, and the first by name on a
    -- tie (MODE alone breaks ties by thread order, so each build could differ)
    SELECT
        spelling.supplier_norm,
        MODE(LOWER(TRIM(spend_line.supplier_type)) ORDER BY LOWER(TRIM(spend_line.supplier_type)))
            AS supplier_type
    FROM {{ ref('int_spend_line') }} AS spend_line
    INNER JOIN {{ ref('int_supplier_match') }} AS spelling
        ON COALESCE(spend_line.supplier, '') = spelling.supplier
    WHERE
        spend_line.line_status = 'line'
        AND LOWER(TRIM(spend_line.supplier_type)) IN (
            'govn', 'public', 'other uk pub', 'large', 'sme', 'small', 'medium', 'micro', 'vcs', 'private',
            'company', 'fgn com'
        )
    GROUP BY spelling.supplier_norm
),

prefixed AS (
    -- "NETWORK RAIL INFRASTRUCTURE": the longest public sector reference of two words or more and ten
    -- characters or more
    SELECT
        spellings.supplier_norm,
        ARG_MAX(reference.reference_norm, LENGTH(reference.reference_norm)) AS reference_norm
    FROM spellings
    INNER JOIN {{ ref('int_sector_reference') }} AS reference
        ON STARTS_WITH(spellings.supplier_norm, reference.reference_norm || ' ')
    WHERE
        reference.recipient_sector <> 'private and third sector'
        AND LENGTH(reference.reference_norm) >= 10
        AND STRPOS(reference.reference_norm, ' ') > 0
    GROUP BY spellings.supplier_norm
),

named AS (
    SELECT
        spellings.supplier_norm,
        spellings.has_company_form,
        spellings.is_ever_company,
        published_type.supplier_type,
        prefixed.reference_norm AS prefix_norm,
        CASE
            WHEN REGEXP_MATCHES(
                    spellings.supplier_norm,
                    '\bNHS\b|NATIONAL HEALTH SERVICE|CLINICAL COMMISSIONING GROUP|\bCCG$'
                    || '|INTEGRATED CARE BOARD|\bICB$|HEALTH BOARD$|HEALTH AND SOCIAL CARE TRUST'
                    || '|UNIVERSITY HOSPITALS?$'
                ) THEN 'NHS'
            -- Academies, free schools and technical colleges that a university sponsors
            WHEN REGEXP_MATCHES(
                    spellings.supplier_norm,
                    '\bUNIVERSITY\b.*(\bACADEM(Y|IES)\b|TECHNICAL COLLEGE|\bSCHOOL$|SCHOOL OF MATH)'
                    || '|COLLEGE AND UNIVERSITY CENTRE'
                ) THEN 'local government and schools'
            -- The ONS has UK universities as non-profit institutions, outside the public sector
            WHEN REGEXP_MATCHES(
                    spellings.supplier_norm,
                    '\bUNIVERSIT(Y|IES)\b|^KING ?S COLLEGE LONDON\b|^IMPERIAL COLLEGE (LONDON|OF SCIENCE)'
                    || '|^LONDON SCHOOL OF (ECONOMICS|HYGIENE)'
                )
                AND NOT REGEXP_MATCHES(spellings.supplier_norm, 'HOSPITAL|\bSCHOOL$')
                THEN 'private and third sector'
            -- Further education and sixth form colleges are statutory corporations, so a college that
            -- always has a company's legal form is a private one. Royal colleges are professional bodies
            WHEN REGEXP_MATCHES(spellings.supplier_norm, '\bCOLLEGES?\b')
                AND NOT spellings.is_always_company
                AND NOT REGEXP_MATCHES(
                    spellings.supplier_norm,
                    'ROYAL COLLEGES? OF |ROYAL COLLEGES\b|COLLEGE (HOSPITAL|HILL|PLACE)|ASSOCIATION'
                ) THEN 'local government and schools'
            -- The police forces are a list because the ONS only has those of England and Wales in local
            -- government: British Transport, MoD, Scottish and overseas police mustn't match
            WHEN
                REGEXP_MATCHES(
                    spellings.supplier_norm,
                    ' COUNCIL$|^LOCAL AUTHORITY FOR |^LONDON BOROUGH OF |^ROYAL BOROUGH OF '
                    || '| (BC|CBC|DC|LBC|MBC|MDC)$|COMBINED( ?AUTHORITY| COUNT(Y|$)|$)'
                    || '|METROPOLITAN BOROUGH|CITY REGION|PASSENGER TRANSPORT EXECUTIVE'
                    || '|ACADEM(Y|IES) TRUST|SCHOOLS? TRUST|LEARNING TRUST|EDUCATION(AL)? TRUST|MULTI ACADEMY'
                    || '|\bACADEMY$|\bSCHOOL$|SIXTH FORM'
                    || '|POLICE( FIRE)? AND CRI(ME)?\b|POLICE CRIME AND|\bPCC$|^PCC FOR |^OPCC'
                    || '|POLICING AND CRIME|CONSTABULARY|CHIEF CONSTABLE'
                    || '|^((NORTH |SOUTH |WEST )?\w+SHIRE( MCA)?|AVON AND SOMERSET|CLEVELAND|CUMBRIA'
                    || '|DEVON AND CORNWALL|DORSET|DURHAM|DYFED POWYS|ESSEX|GREATER MANCHESTER|GWENT'
                    || '|HUMBERSIDE|KENT|MERSEYSIDE|METROPOLITAN|NORFOLK|NORTHUMBRIA|(NORTH|SOUTH) WALES'
                    || '|SUFFOLK|SURREY|SUSSEX|THAMES VALLEY|WEST (MERCIA|MIDLANDS)) POLICE'
                    || '( AUTHORITY| SERVICE|.* (HQ|HEADQUARTERS|UNIT))?$'
                    || '|MAYOR ?S OFFICE FOR POL|FIRE AND RESCUE|NATIONAL PARK AUTHORITY'
                    || '|FIRE (RESCUE |AND EMERGENCY PLAN )?AUTH(ORITY|ORTIY|$)'
                ) THEN 'local government and schools'
        END AS name_rule_sector
    FROM spellings
    LEFT JOIN published_type
        ON spellings.supplier_norm = published_type.supplier_norm
    LEFT JOIN prefixed
        ON spellings.supplier_norm = prefixed.supplier_norm
),

steps AS (
    SELECT
        named.supplier_norm,
        named.supplier_type,
        named.prefix_norm,
        named.name_rule_sector,
        CASE
            WHEN named.supplier_norm IN (
                    SELECT review.supplier_norm FROM {{ ref('supplier_sector_review') }} AS review
                )
                THEN 1
            WHEN REGEXP_FULL_MATCH(
                    named.supplier_norm,
                    '|VARIOUS|MISC.*|SUNDRY.*|UNKNOWN|NOT APPLICABLE|NOT AVAILABLE|N ?A'
                    || '|REDACT.*|.* REDACTED|WITHHELD.*'
                ) THEN 2
            -- A company whose name shrinks to a public body's initials isn't that body (ADR 0038)
            WHEN
                named.supplier_norm IN (
                    SELECT reference.reference_norm FROM {{ ref('int_sector_reference') }} AS reference
                    WHERE reference.sector_source <> 'govuk abbreviation' OR NOT named.is_ever_company
                )
                THEN 3
            WHEN named.name_rule_sector IS NOT NULL THEN 4
            WHEN named.prefix_norm IS NOT NULL THEN 5
            WHEN named.supplier_type IS NOT NULL THEN 6
            WHEN named.has_company_form THEN 7
            ELSE 8
        END AS step
    FROM named
),

dated AS (
    SELECT
        steps.supplier_norm,
        review.valid_from,
        review.valid_to,
        review.recipient_sector,
        'reviewed' AS sector_source
    FROM steps
    INNER JOIN {{ ref('supplier_sector_review') }} AS review
        ON steps.supplier_norm = review.supplier_norm
    WHERE steps.step = 1
    UNION ALL
    SELECT
        steps.supplier_norm,
        reference.valid_from,
        reference.valid_to,
        reference.recipient_sector,
        CASE steps.step WHEN 3 THEN reference.sector_source ELSE 'prefix of ' || reference.sector_source END
            AS sector_source
    FROM steps
    INNER JOIN {{ ref('int_sector_reference') }} AS reference
        ON
        (steps.step = 3 AND steps.supplier_norm = reference.reference_norm)
        OR (steps.step = 5 AND steps.prefix_norm = reference.reference_norm)
),

undated AS (
    SELECT
        supplier_norm,
        DATE '1900-01-01' AS valid_from,
        DATE '2099-12-31' AS valid_to,
        CASE
            WHEN step = 4 THEN name_rule_sector
            WHEN step = 6 AND supplier_type = 'govn' THEN 'central government'
            WHEN step = 6 AND supplier_type IN ('public', 'other uk pub') THEN 'other public sector'
            WHEN step IN (6, 7) THEN 'private and third sector'
            ELSE 'unclassified'
        END AS recipient_sector,
        CASE step
            WHEN 2 THEN 'placeholder name'
            WHEN 4 THEN 'name rule'
            WHEN 6 THEN 'supplier type'
            WHEN 7 THEN 'company name'
            ELSE 'unmatched'
        END AS sector_source
    FROM steps
    WHERE step IN (2, 4, 6, 7, 8)
)

SELECT
    supplier_norm,
    valid_from,
    valid_to,
    recipient_sector,
    sector_source
FROM dated
UNION ALL
SELECT
    supplier_norm,
    valid_from,
    valid_to,
    recipient_sector,
    sector_source
FROM undated
