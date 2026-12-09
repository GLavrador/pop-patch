{% macro strip_bbcode(column) -%}
trim(regexp_replace(regexp_replace(regexp_replace(regexp_replace(regexp_replace(
    coalesce({{ column }}, ''),
    '\[img[^\]]*\].*?\[/img\]', ' ', 'gsi'),
    '\[previewyoutube[^\]]*\].*?\[/previewyoutube\]', ' ', 'gsi'),
    '\{STEAM_CLAN_IMAGE\}\S*', ' ', 'g'),
    '\[/?[a-z0-9*]+(?:[= ][^\]]*)?\]|<[^>]+>', ' ', 'gi'),
    '\s+', ' ', 'g'))
{%- endmacro %}
