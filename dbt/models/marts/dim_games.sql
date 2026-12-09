select
    games.appid,
    games.name as catalog_name,
    apps.name as store_name,
    games.cohort,
    games.hypothesis,
    apps.type,
    apps.is_free,
    apps.release_date,
    apps.first_review_day,
    apps.genres,
    apps.categories
from {{ ref('games') }} as games
left join {{ ref('stg_apps') }} as apps using (appid)
