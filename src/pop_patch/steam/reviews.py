import json
from datetime import UTC, date, datetime, time, timedelta

from pydantic import BaseModel

from pop_patch.steam.http import API_BASE, SteamClient

REVIEWS_URL = f"{API_BASE}/IUserReviewsService/GetAppReviews/v1/"
FILTER_RECENT = 1
REVIEW_TYPE_ALL = 0
PURCHASE_TYPE_ALL = 1


class ReviewTotals(BaseModel):
    positive: int
    negative: int
    total: int


class DailyReviewCount(ReviewTotals):
    appid: int
    day: date


def day_window(day: date) -> tuple[datetime, datetime]:
    start = datetime.combine(day, time.min, tzinfo=UTC)
    return start, start + timedelta(days=1, seconds=-1)


def totals_query(
    appid: int,
    start: datetime,
    end: datetime,
    *,
    purchase_type: int = PURCHASE_TYPE_ALL,
    filter_offtopic_activity: bool = False,
) -> dict[str, object]:
    return {
        "appid": appid,
        "filter": FILTER_RECENT,
        "languages": ["all"],
        "review_type": REVIEW_TYPE_ALL,
        "purchase_type": purchase_type,
        "num_per_page": 1,
        "filter_offtopic_activity": filter_offtopic_activity,
        "date_range_start": int(start.timestamp()),
        "date_range_end": int(end.timestamp()),
    }


def fetch_review_totals(
    client: SteamClient,
    appid: int,
    start: datetime,
    end: datetime,
    *,
    purchase_type: int = PURCHASE_TYPE_ALL,
    filter_offtopic_activity: bool = False,
) -> ReviewTotals:
    query = totals_query(
        appid,
        start,
        end,
        purchase_type=purchase_type,
        filter_offtopic_activity=filter_offtopic_activity,
    )
    payload = client.get_json(REVIEWS_URL, {"input_json": json.dumps(query)})
    summary = payload["response"].get("query_summary", {})
    return ReviewTotals(
        positive=summary.get("total_positive", 0),
        negative=summary.get("total_negative", 0),
        total=summary.get("total_reviews", 0),
    )


def fetch_daily_count(
    client: SteamClient,
    appid: int,
    day: date,
    *,
    purchase_type: int = PURCHASE_TYPE_ALL,
    filter_offtopic_activity: bool = False,
) -> DailyReviewCount:
    totals = fetch_review_totals(
        client,
        appid,
        *day_window(day),
        purchase_type=purchase_type,
        filter_offtopic_activity=filter_offtopic_activity,
    )
    return DailyReviewCount(appid=appid, day=day, **totals.model_dump())
