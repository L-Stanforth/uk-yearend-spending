{# The columns that identify one OSCAR figure, so the same figure held at two statuses shares a key. #}
{% macro oscar_status_key() -%}
    fy,
    version_code,
    fiscal_month,
    organisation_code,
    account_code,
    segment_code,
    counter_organisation_code,
    type_code,
    control_budget_l0,
    control_budget_l1
{%- endmacro %}
