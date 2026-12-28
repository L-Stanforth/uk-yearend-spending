{#
  K19 (doc 03): an ONS sector classification as one of doc 03's six recipient sectors. A public body
  with NHS in its name is NHS (the ONS has most as central government, NHS Blood and Transplant as a
  public corporation). Every class outside the public sector (private corporations, non-profit
  institutions, "Not in the Public Sector") is private and third sector. Null for a blank class.
#}
{% macro ons_recipient_sector(classification, name) -%}
    CASE
        WHEN TRIM({{ classification }}) = '' THEN NULL
        WHEN NOT (
            LOWER({{ classification }}) LIKE 'central government%'
            OR LOWER({{ classification }}) LIKE 'local government%'
            OR LOWER({{ classification }}) LIKE 'public%'
            OR LOWER({{ classification }}) LIKE 'central bank%'
        ) THEN 'private and third sector'
        WHEN REGEXP_MATCHES(UPPER({{ name }}), '\bNHS\b|NATIONAL HEALTH SERVICE') THEN 'NHS'
        WHEN LOWER({{ classification }}) LIKE 'central government%' THEN 'central government'
        WHEN LOWER({{ classification }}) LIKE 'local government%' THEN 'local government and schools'
        ELSE 'other public sector'
    END
{%- endmacro %}
