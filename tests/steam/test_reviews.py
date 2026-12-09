import json
from datetime import date

import httpx

from pop_patch.steam.reviews import fetch_daily_count


def reviews_response(summary: dict) -> httpx.Response:
    return httpx.Response(
        200,
        json={
            "response": {
                "query_summary": summary,
                "reviews": [
                    {
                        "recommendationid": "1",
                        "author": {"steamid": "76561190000000000", "playtime_at_review": 60},
                        "review": "text",
                        "voted_up": False,
                    }
                ],
                "cursor": "AoJ4dWbd9I8CfMQ=",
                "total_matching": summary.get("total_reviews", 0),
            }
        },
    )


def test_daily_count_reads_one_utc_day_with_fixed_filters(make_client):
    queries = []

    def handler(request: httpx.Request) -> httpx.Response:
        queries.append(json.loads(request.url.params["input_json"]))
        return reviews_response(
            {
                "num_reviews": 1,
                "review_score": 5,
                "review_score_desc": "Mixed",
                "total_positive": 50428,
                "total_negative": 38164,
                "total_reviews": 88592,
            }
        )

    count = fetch_daily_count(make_client(handler), 553850, date(2024, 5, 4))

    assert count.model_dump() == {
        "appid": 553850,
        "day": date(2024, 5, 4),
        "positive": 50428,
        "negative": 38164,
        "total": 88592,
    }
    query = queries[0]
    assert (query["date_range_start"], query["date_range_end"]) == (1714780800, 1714867199)
    assert query["languages"] == ["all"]
    assert query["purchase_type"] == 1
    assert query["filter_offtopic_activity"] is False
    assert query["review_type"] == 0


def test_day_without_reviews_counts_zero(make_client):
    count = fetch_daily_count(
        make_client(lambda request: reviews_response({"num_reviews": 0})), 1, date(2024, 1, 1)
    )

    assert (count.positive, count.negative, count.total) == (0, 0, 0)
