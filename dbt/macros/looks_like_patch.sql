{% macro looks_like_patch(column) -%}
regexp_matches(
    {{ column }},
    '(?i)\b(?:patch|hotfix|hot-fix|update|changelog|release notes|fixes|bug ?fix(?:es)?)\b|\bv?\d+\.\d+(?:\.\d+)*[a-z]?\b'
)
{%- endmacro %}
