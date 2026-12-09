from datetime import date

import httpx
import pytest

from pop_patch.steam.store import fetch_app_details, fetch_review_histogram, parse_release_date


def test_app_details_parses_release_date_and_genres(make_client):
    payload = {
        "553850": {
            "success": True,
            "data": {
                "type": "game",
                "name": "HELLDIVERS™ 2",
                "is_free": False,
                "release_date": {"coming_soon": False, "date": "8 Feb, 2024"},
                "genres": [{"id": "1", "description": "Action"}],
                "categories": [{"id": 9, "description": "Online Co-op"}],
            },
        }
    }

    details = fetch_app_details(
        make_client(lambda request: httpx.Response(200, json=payload)), 553850
    )

    assert details is not None
    assert details.name == "HELLDIVERS™ 2"
    assert details.release_date == date(2024, 2, 8)
    assert details.genres == ["Action"]
    assert details.categories == ["Online Co-op"]


def test_app_details_is_none_when_store_has_no_data(make_client):
    client = make_client(lambda request: httpx.Response(200, json={"1": {"success": False}}))

    assert fetch_app_details(client, 1) is None


def test_review_histogram_parses_monthly_rollups(make_client):
    payload = {
        "success": 1,
        "results": {
            "start_date": 1707350400,
            "end_date": 1796774400,
            "weeks": [],
            "rollup_type": "month",
            "rollups": [
                {"date": 1706745600, "recommendations_up": 119827, "recommendations_down": 40360}
            ],
            "recent": [{"date": 1796774400, "recommendations_up": 18, "recommendations_down": 25}],
        },
    }

    histogram = fetch_review_histogram(
        make_client(lambda request: httpx.Response(200, json=payload)), 553850
    )

    assert histogram is not None
    assert histogram.start_date.date() == date(2024, 2, 8)
    assert histogram.rollups[0].date.date() == date(2024, 2, 1)
    assert histogram.rollups[0].recommendations_down == 40360
    assert histogram.recent[0].recommendations_up == 18


def test_review_histogram_is_none_for_a_game_without_reviews(make_client):
    payload = {
        "success": 1,
        "results": {"start_date": None, "end_date": None, "rollup_type": "week", "recent": []},
    }

    histogram = fetch_review_histogram(
        make_client(lambda request: httpx.Response(200, json=payload)), 1422450
    )

    assert histogram is None


@pytest.mark.parametrize(
    ("text", "expected"),
    [
        ("8 Feb, 2024", date(2024, 2, 8)),
        ("Feb 8, 2024", date(2024, 2, 8)),
        ("8 February, 2024", date(2024, 2, 8)),
        ("Coming soon", None),
    ],
)
def test_parse_release_date(text, expected):
    assert parse_release_date(text) == expected
