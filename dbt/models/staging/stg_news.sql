with latest as (
    select *
    from {{ source('bronze', 'news') }}
    qualify row_number() over (partition by gid order by fetched_at desc) = 1
),

cleaned as (
    select
        *,
        {{ strip_bbcode('contents') }} as body
    from latest
)

select
    gid,
    appid,
    "date" as published_at,
    cast("date" as date) as published_day,
    title,
    url,
    tags,
    list_contains(tags, 'patchnotes') as has_patchnotes_tag,
    {{ looks_like_patch('title') }} as title_looks_like_patch,
    body,
    length(body) as body_length,
    fetched_at
from cleaned
