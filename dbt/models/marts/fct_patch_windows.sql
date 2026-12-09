with patches as (
    select appid, patch_day, announcements
    from {{ ref('fct_patches') }}
),

windows as (
    select unnest([7, 14, 30]) as window_days
),

measured as (
    select
        patches.appid,
        patches.patch_day,
        patches.announcements,
        windows.window_days,
        sum(days.positive) filter (where days.day < patches.patch_day) as positive_before,
        sum(days.total) filter (where days.day < patches.patch_day) as total_before,
        count(days.day) filter (where days.day < patches.patch_day) as days_before,
        sum(days.positive) filter (where days.day >= patches.patch_day) as positive_after,
        sum(days.total) filter (where days.day >= patches.patch_day) as total_after,
        count(days.day) filter (where days.day >= patches.patch_day) as days_after
    from patches
    cross join windows
    left join {{ ref('stg_review_days') }} as days
        on days.appid = patches.appid
        and days.day >= patches.patch_day - windows.window_days
        and days.day < patches.patch_day + windows.window_days
    group by all
),

nearby as (
    select
        patches.appid,
        patches.patch_day,
        windows.window_days,
        count(other.patch_day) as nearby_patch_days
    from patches
    cross join windows
    left join patches as other
        on other.appid = patches.appid
        and other.patch_day <> patches.patch_day
        and other.patch_day > patches.patch_day - windows.window_days
        and other.patch_day < patches.patch_day + windows.window_days
    group by all
),

shares as (
    select
        measured.*,
        nearby.nearby_patch_days,
        positive_before / nullif(total_before, 0) as share_before,
        positive_after / nullif(total_after, 0) as share_after
    from measured
    inner join nearby using (appid, patch_day, window_days)
)

select
    appid,
    patch_day,
    window_days,
    announcements,
    coalesce(positive_before, 0) as positive_before,
    coalesce(total_before, 0) as total_before,
    coalesce(positive_after, 0) as positive_after,
    coalesce(total_after, 0) as total_after,
    share_before,
    share_after,
    round((share_after - share_before) * 100, 2) as delta_points,
    round(total_after / nullif(total_before, 0), 3) as volume_ratio,
    days_before,
    days_after,
    days_before = window_days and days_after = window_days as is_complete,
    nearby_patch_days,
    nearby_patch_days = 0 as is_isolated,
    cast(appid as varchar) || '|' || cast(patch_day as varchar) || '|' || cast(window_days as varchar)
        as window_key
from shares
