from datetime import datetime

from pydantic import BaseModel, Field

from pop_patch.steam.http import API_BASE, SteamClient

NEWS_URL = f"{API_BASE}/ISteamNews/GetNewsForApp/v2/"
ANNOUNCEMENTS_FEED = "steam_community_announcements"


class NewsItem(BaseModel):
    gid: str
    appid: int
    title: str
    url: str
    is_external_url: bool = False
    contents: str = ""
    feedlabel: str = ""
    feedname: str = ""
    feed_type: int = 0
    date: datetime
    tags: list[str] = Field(default_factory=list)


def fetch_news(
    client: SteamClient,
    appid: int,
    since: datetime | None = None,
    page_size: int = 100,
) -> list[NewsItem]:
    items: dict[str, NewsItem] = {}
    end_date: int | None = None
    while True:
        params: dict[str, str | int] = {
            "appid": appid,
            "count": page_size,
            "maxlength": 0,
            "feeds": ANNOUNCEMENTS_FEED,
            "format": "json",
        }
        if end_date is not None:
            params["enddate"] = end_date
        payload = client.get_json(NEWS_URL, params)
        page = [NewsItem.model_validate(raw) for raw in payload["appnews"].get("newsitems", [])]
        fresh = [item for item in page if item.gid not in items]
        if not fresh:
            break
        items.update((item.gid, item) for item in fresh)
        oldest = min(item.date for item in page)
        if since is not None and oldest < since:
            break
        end_date = int(oldest.timestamp()) + 1
    kept = [item for item in items.values() if since is None or item.date >= since]
    return sorted(kept, key=lambda item: item.date, reverse=True)
