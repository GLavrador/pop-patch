from datetime import date, datetime

from pydantic import BaseModel

from pop_patch.steam.http import STORE_BASE, SteamClient

APPDETAILS_URL = f"{STORE_BASE}/api/appdetails"
RELEASE_DATE_FORMATS = ("%d %b, %Y", "%b %d, %Y", "%d %B, %Y", "%B %d, %Y")


class AppDetails(BaseModel):
    appid: int
    name: str
    type: str
    is_free: bool
    coming_soon: bool
    release_date_text: str
    release_date: date | None
    genres: list[str]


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
        {"appids": appid, "l": "english", "filters": "basic,release_date,genres"},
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
    )
