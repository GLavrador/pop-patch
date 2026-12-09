from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from pop_patch.bronze import ParquetBronze

BRONZE = Path(__file__).resolve().parents[1] / "tests" / "fixtures" / "data" / "bronze"
FETCHED_AT = datetime(2024, 4, 11, tzinfo=UTC)
STAMP = {"run_id": "fixture", "fetched_at": FETCHED_AT}
HELLDIVERS, DEEP_ROCK = 553850, 548430
PATCH_DAY = date(2024, 3, 10)
FIRST_DAY, LAST_DAY = date(2024, 2, 20), date(2024, 4, 10)


def news(gid: str, appid: int, title: str, day: date, tags: list[str]) -> dict:
    return {
        "gid": gid,
        "appid": appid,
        "title": title,
        "url": f"https://example.com/{gid}",
        "is_external_url": True,
        "contents": f"[h1]{title}[/h1][list][*]Balance changes[/list]",
        "feedlabel": "Community Announcements",
        "feedname": "steam_community_announcements",
        "feed_type": 1,
        "date": datetime.combine(day, datetime.min.time(), tzinfo=UTC) + timedelta(hours=15),
        "tags": tags,
    } | STAMP


def review_day(appid: int, day: date, positive: int, fetched_at: datetime = FETCHED_AT) -> dict:
    return {
        "appid": appid,
        "day": day,
        "positive": positive,
        "negative": 100 - positive,
        "total": 100,
        "run_id": "fixture",
        "fetched_at": fetched_at,
    }


def main() -> None:
    store = ParquetBronze(BRONZE)
    store.append(
        "apps",
        [
            {"appid": HELLDIVERS, "name": "HELLDIVERS 2", "type": "game", "is_free": False}
            | {"first_review_day": date(2024, 2, 8)}
            | STAMP,
            {"appid": DEEP_ROCK, "name": "Deep Rock Galactic", "type": "game", "is_free": False}
            | {"first_review_day": date(2018, 2, 28)}
            | STAMP,
        ],
    )
    store.append(
        "news",
        [
            news("1", HELLDIVERS, "New Warbond", PATCH_DAY - timedelta(days=5), []),
            news("2", HELLDIVERS, "Patch 1.000.100", PATCH_DAY, ["patchnotes"]),
            news("3", DEEP_ROCK, "PATCH NOTES - S06.01", PATCH_DAY + timedelta(days=2), []),
        ],
    )
    days = [FIRST_DAY + timedelta(days=offset) for offset in range((LAST_DAY - FIRST_DAY).days + 1)]
    rows = [review_day(HELLDIVERS, day, 80 if day < PATCH_DAY else 60) for day in days]
    rows += [review_day(DEEP_ROCK, day, 95) for day in days]
    rows.append(review_day(HELLDIVERS, LAST_DAY, 10, FETCHED_AT - timedelta(days=1)))
    store.append("review_days", rows)


if __name__ == "__main__":
    main()
