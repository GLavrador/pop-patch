from datetime import date

import httpx
import pytest

from pop_patch.steam.store import fetch_app_details, parse_release_date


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


def test_app_details_is_none_when_store_has_no_data(make_client):
    client = make_client(lambda request: httpx.Response(200, json={"1": {"success": False}}))

    assert fetch_app_details(client, 1) is None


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
