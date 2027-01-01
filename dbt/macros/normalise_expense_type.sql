{#- An expense type as map_expense_type keys it: lower case, single spaces, trimmed, no leading
    account code of three or more digits. A blank type is ''. -#}
{% macro normalise_expense_type(expense_type) -%}
    TRIM(
        REGEXP_REPLACE(
            TRIM(REGEXP_REPLACE(LOWER(COALESCE({{ expense_type }}, '')), '\s+', ' ', 'g')),
            '^[0-9]{3,}\s*-?\s*',
            ''
        )
    )
{%- endmacro %}
