import httpx
import pytest

from pop_patch.steam.http import RetryableStatusError, retry_after_seconds

URL = "https://api.steampowered.com/ISteamNews/GetNewsForApp/v2/"


def test_paces_consecutive_calls(make_client, fake_time):
    client = make_client(lambda request: httpx.Response(200, json={}), rate_per_second=2.0)

    for _ in range(3):
        client.get_json(URL)

    assert fake_time.sleeps == [0.5, 0.5]
    assert client.calls == 3


def test_retries_throttled_call_after_retry_after(make_client, fake_time):
    responses = iter(
        [
            httpx.Response(429, headers={"Retry-After": "7"}),
            httpx.Response(200, json={"ok": True}),
        ]
    )
    client = make_client(lambda request: next(responses))

    assert client.get_json(URL) == {"ok": True}
    assert fake_time.sleeps == [7.0]
    assert client.throttled == 1
    assert client.calls == 2


def test_gives_up_after_max_attempts(make_client):
    client = make_client(lambda request: httpx.Response(503), max_attempts=3)

    with pytest.raises(RetryableStatusError):
        client.get_json(URL)
    assert client.calls == 3


def test_does_not_follow_redirects(make_client):
    client = make_client(
        lambda request: httpx.Response(302, headers={"Location": "https://store.steampowered.com/"})
    )

    with pytest.raises(httpx.HTTPStatusError):
        client.get_json("https://store.steampowered.com/appreviews/553850?json=1")
    assert client.calls == 1


@pytest.mark.parametrize(
    ("header", "expected"),
    [("12", 12.0), ("-3", 0.0), ("Wed, 21 Oct 2015 07:28:00 GMT", 0.0), ("soon", None)],
)
def test_retry_after_seconds(header, expected):
    response = httpx.Response(429, headers={"Retry-After": header})

    assert retry_after_seconds(response) == expected
