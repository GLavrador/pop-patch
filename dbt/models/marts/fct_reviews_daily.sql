with rolled as (
    select
        appid,
        day,
        positive,
        negative,
        total,
        review_day_key,
        sum(positive) over last_7 as positive_7d,
        sum(total) over last_7 as total_7d,
        sum(positive) over last_28 as positive_28d,
        sum(total) over last_28 as total_28d
    from {{ ref('stg_review_days') }}
    window
        last_7 as (
            partition by appid order by day
            range between interval 6 days preceding and current row
        ),
        last_28 as (
            partition by appid order by day
            range between interval 27 days preceding and current row
        )
)

select
    appid,
    day,
    positive,
    negative,
    total,
    positive / nullif(total, 0) as share_positive,
    positive_7d,
    total_7d,
    positive_7d / nullif(total_7d, 0) as share_positive_7d,
    positive_28d,
    total_28d,
    positive_28d / nullif(total_28d, 0) as share_positive_28d,
    review_day_key
from rolled
