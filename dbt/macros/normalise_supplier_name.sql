{#
  K19 (doc 03): a supplier or organisation name in one canonical form, so "Student Loans Company Ltd"
  and "STUDENT LOANS COMPANY LIMITED" match, and so do "UK Health Security Agency (UKHSA)" and
  "00000071 - HM Revenue & Customs". In order: upper case; bracketed text dropped; & as AND;
  punctuation as spaces; a leading supplier number (five digits or more) and a leading THE dropped;
  "H M" as HM; a "trading as" (T/A, T/AS) tail dropped; a trailing account code like DHSC's CBA033 dropped;
  CC as COUNTY COUNCIL; trailing legal forms and UK dropped.
#}
{% macro normalise_supplier_name(name) -%}
    REGEXP_REPLACE(
        REGEXP_REPLACE(
            REGEXP_REPLACE(
                REGEXP_REPLACE(
                    REGEXP_REPLACE(
                        REGEXP_REPLACE(
                            TRIM(REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(REGEXP_REPLACE(
                                UPPER(COALESCE({{ name }}, '')),
                                '\([^)]*\)', ' ', 'g'), '&', ' AND ', 'g'), '[^A-Z0-9 ]', ' ', 'g'), '\s+', ' ', 'g')),
                            '^(\d{5,} )?(THE )?', ''
                        ),
                        '^H M ', 'HM '
                    ),
                    ' (T ?A|T AS|TRADING AS)\b.*$', ''
                ),
                ' [A-Z]{1,4}\d{3,4}$', ''
            ),
            ' CC$', ' COUNTY COUNCIL'
        ),
        '( (LIMITED|LTD|PLC|LLP|LP|L P|INC|INCORPORATED|LLC|CORP|CORPORATION|GMBH|AG|SA|BV|NV|CIC|CIO|UK|U K))+$', ''
    )
{%- endmacro %}
