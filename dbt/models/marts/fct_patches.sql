select
    appid,
    published_day as patch_day,
    count(*) as announcements,
    list(title order by published_at) as titles,
    list(gid order by published_at) as gids,
    cast(appid as varchar) || '|' || cast(published_day as varchar) as patch_key
from {{ ref('fct_announcements') }}
where is_patch
group by appid, published_day
