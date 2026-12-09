import json
from datetime import UTC, date, datetime, time

import httpx

from pop_patch.bronze import ParquetBronze
from pop_patch.collect import Run, collect_apps, collect_news, collect_reviews, days_to_fetch

TODAY = date(2024, 1, 11)


def news_item(gid: str, timestamp: int) -> dict:
    return {
        "gid": gid,
        "appid": 10,
        "title": f"Patch {gid}",
        "url": f"https://example.com/{gid}",
        "is_external_url": True,
        "contents": "[p]Fixes[/p]",
        "feedlabel": "Community Announcements",
        "feedname": "steam_community_announcements",
        "feed_type": 1,
        "date": timestamp,
    }


class FakeSteam:
    def __init__(
        self,
        first_review: dict[int, date],
        failing: frozenset[int] = frozenset(),
        news: dict[int, list[dict]] | None = None,
    ) -> None:
        self.first_review = first_review
        self.failing = failing
        self.news = news or {}
        self.review_days: list[tuple[int, date]] = []

    def __call__(self, request: httpx.Request) -> httpx.Response:
        path = request.url.path
        if path.endswith("/api/appdetails"):
            return self.app_details(int(request.url.params["appids"]))
        if "/appreviewhistogram/" in path:
            return self.histogram(int(path.rsplit("/", 1)[-1]))
        if path.endswith("/GetAppReviews/v1/"):
            return self.reviews(json.loads(request.url.params["input_json"]))
        if path.endswith("/GetNewsForApp/v2/"):
            items = self.news.get(int(request.url.params["appid"]), [])
            return httpx.Response(200, json={"appnews": {"newsitems": items, "count": len(items)}})
        return httpx.Response(404)

    def app_details(self, appid: int) -> httpx.Response:
        data = {
            "type": "game",
            "name": f"Game {appid}",
            "is_free": False,
            "release_date": {"coming_soon": False, "date": "1 Jan, 2020"},
            "genres": [{"description": "Action"}],
            "categories": [{"description": "Online Co-op"}],
        }
        return httpx.Response(200, json={str(appid): {"success": True, "data": data}})

    def histogram(self, appid: int) -> httpx.Response:
        start = int(datetime.combine(self.first_review[appid], time.min, tzinfo=UTC).timestamp())
        results = {"start_date": start, "end_date": start, "rollup_type": "month", "rollups": []}
        return httpx.Response(200, json={"success": 1, "results": results})

    def reviews(self, query: dict) -> httpx.Response:
        if query["appid"] in self.failing:
            return httpx.Response(500)
        day = datetime.fromtimestamp(query["date_range_start"], UTC).date()
        self.review_days.append((query["appid"], day))
        summary = {"total_positive": 3, "total_negative": 1, "total_reviews": 4}
        return httpx.Response(200, json={"response": {"query_summary": summary, "reviews": []}})


def test_days_to_fetch_skips_known_days_but_rereads_the_last_ones():
    known = {date(2024, 1, day) for day in range(1, 11) if day != 5}

    days = days_to_fetch(date(2024, 1, 1), date(2024, 1, 10), known)

    assert days == [date(2024, 1, day) for day in (5, 8, 9, 10)]


def test_reviews_start_at_first_review_and_a_second_run_only_rereads(make_client, tmp_path):
    steam = FakeSteam(first_review={10: date(2024, 1, 6)})
    store = ParquetBronze(tmp_path)
    client = make_client(steam)

    collect_apps(client, store, [10], Run("test"))
    collect_reviews(client, store, [10], Run("test"), today=TODAY)
    first_run = list(steam.review_days)
    collect_reviews(client, store, [10], Run("test"), today=TODAY)

    assert first_run == [(10, date(2024, 1, day)) for day in range(6, 11)]
    assert steam.review_days[len(first_run) :] == [(10, date(2024, 1, day)) for day in (8, 9, 10)]
    with store.connect() as db:
        keys = db.execute("SELECT count(*) FROM (SELECT DISTINCT appid, day FROM review_days)")
        assert keys.fetchone() == (5,)


def test_news_second_run_appends_nothing(make_client, tmp_path):
    steam = FakeSteam(
        first_review={}, news={10: [news_item("2", 1_700_000_000), news_item("1", 1_690_000_000)]}
    )
    store = ParquetBronze(tmp_path)
    client = make_client(steam)
    first, second = Run("test"), Run("test")

    collect_news(client, store, [10], first)
    collect_news(client, store, [10], second)

    assert (first.rows["news"], second.rows["news"]) == (2, 0)


def test_apps_are_refreshed_only_when_stale(make_client, tmp_path):
    store = ParquetBronze(tmp_path)
    client = make_client(FakeSteam(first_review={10: date(2024, 1, 6)}))

    collect_apps(client, store, [10], Run("test"))
    calls = client.calls
    collect_apps(client, store, [10], Run("test"))

    assert calls == 2
    assert client.calls == calls


def test_a_failing_game_is_recorded_and_the_others_continue(make_client, tmp_path):
    steam = FakeSteam(first_review={}, failing=frozenset({10}))
    run = Run("test")

    collect_reviews(
        make_client(steam, max_attempts=1),
        ParquetBronze(tmp_path),
        [10, 20],
        run,
        start=date(2024, 1, 9),
        today=TODAY,
    )

    assert len(run.errors) == 1
    assert run.errors[0].startswith("reviews 10 2024-01-09")
    assert run.rows["review_days"] == 2
