select
    appid,
    day,
    positive,
    negative,
    total,
    cast(appid as varchar) || '|' || cast(day as varchar) as review_day_key,
    fetched_at
from {{ source('bronze', 'review_days') }}
qualify row_number() over (partition by appid, day order by fetched_at desc) = 1
