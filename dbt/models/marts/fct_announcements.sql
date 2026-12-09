select
    gid,
    appid,
    published_at,
    published_day,
    title,
    url,
    has_patchnotes_tag,
    title_looks_like_patch,
    has_patchnotes_tag or title_looks_like_patch as is_patch,
    body_length
from {{ ref('stg_news') }}
