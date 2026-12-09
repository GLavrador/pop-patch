from datetime import UTC, datetime

import httpx

from pop_patch.steam.news import fetch_news


def news_item(gid: str, timestamp: int, tags: list[str] | None = None) -> dict:
    item = {
        "gid": gid,
        "title": f"Update {gid}",
        "url": f"https://steamstore-a.akamaihd.net/news/externalpost/steam_community_announcements/{gid}",
        "is_external_url": True,
        "author": "community manager",
        "contents": "[h1]Fixes[/h1][list][*]Crash on launch[/list]",
        "feedlabel": "Community Announcements",
        "date": timestamp,
        "feedname": "steam_community_announcements",
        "feed_type": 1,
        "appid": 10,
    }
    if tags is not None:
        item["tags"] = tags
    return item


def news_page(*items: dict) -> httpx.Response:
    return httpx.Response(
        200, json={"appnews": {"appid": 10, "newsitems": list(items), "count": 3}}
    )


def test_pages_backwards_until_nothing_new(make_client):
    pages = {
        None: news_page(news_item("3", 300, ["patchnotes"]), news_item("2", 200)),
        "201": news_page(news_item("2", 200), news_item("1", 100)),
        "101": news_page(news_item("1", 100)),
    }
    requests = []

    def handler(request: httpx.Request) -> httpx.Response:
        requests.append(request.url.params)
        return pages[request.url.params.get("enddate")]

    items = fetch_news(make_client(handler), 10)

    assert [item.gid for item in items] == ["3", "2", "1"]
    assert [params.get("enddate") for params in requests] == [None, "201", "101"]
    assert requests[0]["feeds"] == "steam_community_announcements"
    assert requests[0]["maxlength"] == "0"
    assert items[0].tags == ["patchnotes"]
    assert items[1].tags == []


def test_stops_paging_once_older_than_since(make_client):
    calls = []

    def handler(request: httpx.Request) -> httpx.Response:
        calls.append(request)
        return news_page(news_item("2", 2_000_000_000), news_item("1", 1_000_000_000))

    items = fetch_news(make_client(handler), 10, since=datetime(2020, 1, 1, tzinfo=UTC))

    assert [item.gid for item in items] == ["2"]
    assert len(calls) == 1


def test_drops_the_post_author(make_client):
    items = fetch_news(make_client(lambda request: news_page(news_item("1", 100))), 10)

    assert "author" not in items[0].model_dump()
