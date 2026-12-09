select
    appid,
    name,
    type,
    is_free,
    release_date,
    genres,
    categories,
    first_review_day,
    fetched_at
from {{ source('bronze', 'apps') }}
qualify row_number() over (partition by appid order by fetched_at desc) = 1
