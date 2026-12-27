{# ADR 0006 section 6: 2020-21 and 2021-22 ran under the COVID regime and are flagged, or left out of the gate. #}
{% macro is_covid_regime(fy_column) -%}
    {{ fy_column }} IN ('2020-21', '2021-22')
{%- endmacro %}
