from datetime import date, datetime

from pydantic import BaseModel

from pop_patch.steam.http import STORE_BASE, SteamClient

APPDETAILS_URL = f"{STORE_BASE}/api/appdetails"
HISTOGRAM_URL = f"{STORE_BASE}/appreviewhistogram/{{appid}}"
RELEASE_DATE_FORMATS = ("%d %b, %Y", "%b %d, %Y", "%d %B, %Y", "%B %d, %Y")


class HistogramBucket(BaseModel):
    date: datetime
    recommendations_up: int
    recommendations_down: int


class ReviewHistogram(BaseModel):
    start_date: datetime
    end_date: datetime
    rollup_type: str
    rollups: list[HistogramBucket]
    recent: list[HistogramBucket] = []


class AppDetails(BaseModel):
    appid: int
    name: str
    type: str
    is_free: bool
    coming_soon: bool
    release_date_text: str
    release_date: date | None
    genres: list[str]
    categories: list[str] = []


def parse_release_date(text: str) -> date | None:
    for fmt in RELEASE_DATE_FORMATS:
        try:
            return datetime.strptime(text, fmt).date()
        except ValueError:
            continue
    return None


def fetch_app_details(client: SteamClient, appid: int) -> AppDetails | None:
    payload = client.get_json(
        APPDETAILS_URL,
        {"appids": appid, "l": "english", "filters": "basic,release_date,genres,categories"},
    )
    entry = payload.get(str(appid)) or {}
    if not entry.get("success"):
        return None
    data = entry["data"]
    release = data.get("release_date", {})
    text = release.get("date", "")
    return AppDetails(
        appid=appid,
        name=data["name"],
        type=data.get("type", ""),
        is_free=data.get("is_free", False),
        coming_soon=release.get("coming_soon", False),
        release_date_text=text,
        release_date=parse_release_date(text),
        genres=[genre["description"] for genre in data.get("genres", [])],
        categories=[category["description"] for category in data.get("categories", [])],
    )


def fetch_review_histogram(client: SteamClient, appid: int) -> ReviewHistogram | None:
    payload = client.get_json(
        HISTOGRAM_URL.format(appid=appid), {"l": "english", "review_score_preference": 0}
    )
    results = payload.get("results") or {}
    if not payload.get("success") or results.get("start_date") is None:
        return None
    return ReviewHistogram.model_validate(results)
