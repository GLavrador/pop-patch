import uuid
from collections import defaultdict
from collections.abc import Callable
from dataclasses import dataclass, field
from datetime import UTC, date, datetime, timedelta

import httpx

from pop_patch.bronze import BronzeStore
from pop_patch.steam.http import RetryableStatusError, SteamClient
from pop_patch.steam.news import fetch_news
from pop_patch.steam.reviews import fetch_daily_count
from pop_patch.steam.store import fetch_app_details, fetch_review_histogram

START = date(2023, 1, 1)
RECHECK_DAYS = 3
NEWS_OVERLAP = timedelta(days=7)
APPS_MAX_AGE = timedelta(days=7)
BATCH = 500
FETCH_ERRORS = (httpx.HTTPError, RetryableStatusError, KeyError, ValueError)

Progress = Callable[[str], None]


def utc_now() -> datetime:
    return datetime.now(UTC)


def quiet(_message: str) -> None:
    pass


@dataclass
class Run:
    command: str
    run_id: str = field(default_factory=lambda: f"{utc_now():%Y%m%dT%H%M%S}-{uuid.uuid4().hex[:6]}")
    started_at: datetime = field(default_factory=utc_now)
    rows: defaultdict[str, int] = field(default_factory=lambda: defaultdict(int))
    errors: list[str] = field(default_factory=list)

    def stamp(self) -> dict[str, object]:
        return {"run_id": self.run_id, "fetched_at": utc_now()}


def collect_apps(
    client: SteamClient,
    store: BronzeStore,
    appids: list[int],
    run: Run,
    progress: Progress = quiet,
) -> None:
    with store.connect() as db:
        fetched = dict(
            db.execute("SELECT appid, epoch(max(fetched_at)) FROM apps GROUP BY appid").fetchall()
        )
    oldest_fresh = (utc_now() - APPS_MAX_AGE).timestamp()
    rows = []
    for appid in appids:
        if fetched.get(appid, 0) > oldest_fresh:
            continue
        try:
            details = fetch_app_details(client, appid)
            histogram = fetch_review_histogram(client, appid)
        except FETCH_ERRORS as error:
            run.errors.append(f"apps {appid}: {error}")
            continue
        if details is None:
            run.errors.append(f"apps {appid}: no store data")
            continue
        first_review_day = histogram.start_date.date() if histogram else None
        rows.append(details.model_dump() | {"first_review_day": first_review_day} | run.stamp())
    run.rows["apps"] += store.append("apps", rows)
    progress(f"apps: {len(rows)} refreshed")


def collect_news(
    client: SteamClient,
    store: BronzeStore,
    appids: list[int],
    run: Run,
    progress: Progress = quiet,
) -> None:
    with store.connect() as db:
        stored = db.execute("SELECT appid, gid, epoch(date) FROM news").fetchall()
    known: defaultdict[int, set[str]] = defaultdict(set)
    newest: dict[int, float] = {}
    for appid, gid, seconds in stored:
        known[appid].add(gid)
        newest[appid] = max(newest.get(appid, seconds), seconds)
    for appid in appids:
        since = None
        if appid in newest:
            since = datetime.fromtimestamp(newest[appid], UTC) - NEWS_OVERLAP
        try:
            items = fetch_news(client, appid, since=since)
        except FETCH_ERRORS as error:
            run.errors.append(f"news {appid}: {error}")
            continue
        rows = [item.model_dump() | run.stamp() for item in items if item.gid not in known[appid]]
        run.rows["news"] += store.append("news", rows)
        progress(f"news {appid}: {len(rows)} new")


def days_to_fetch(
    first: date, last: date, known: set[date], recheck: int = RECHECK_DAYS
) -> list[date]:
    recent = last - timedelta(days=recheck - 1)
    days = (first + timedelta(days=offset) for offset in range((last - first).days + 1))
    return [day for day in days if day >= recent or day not in known]


def collect_reviews(
    client: SteamClient,
    store: BronzeStore,
    appids: list[int],
    run: Run,
    start: date = START,
    today: date | None = None,
    progress: Progress = quiet,
) -> None:
    last = (today or utc_now().date()) - timedelta(days=1)
    with store.connect() as db:
        first_days = dict(
            db.execute(
                "SELECT appid, arg_max(first_review_day, fetched_at) FROM apps GROUP BY appid"
            ).fetchall()
        )
        stored = db.execute("SELECT appid, day FROM review_days").fetchall()
    known: defaultdict[int, set[date]] = defaultdict(set)
    for appid, day in stored:
        known[appid].add(day)
    for appid in appids:
        first = max(start, first_days.get(appid) or start)
        todo = days_to_fetch(first, last, known[appid])
        progress(f"reviews {appid}: {len(todo)} days from {first}")
        rows: list[dict] = []
        for day in todo:
            try:
                count = fetch_daily_count(client, appid, day)
            except FETCH_ERRORS as error:
                run.errors.append(f"reviews {appid} {day}: {error}")
                break
            rows.append(count.model_dump() | run.stamp())
            if len(rows) == BATCH:
                run.rows["review_days"] += store.append("review_days", rows)
                rows = []
                progress(
                    f"reviews {appid}: up to {day}, "
                    f"calls={client.calls} throttled={client.throttled}"
                )
        run.rows["review_days"] += store.append("review_days", rows)


def review_progress(
    store: BronzeStore, appids: list[int], start: date = START, today: date | None = None
) -> tuple[int, int]:
    last = (today or utc_now().date()) - timedelta(days=1)
    with store.connect() as db:
        first_days = dict(
            db.execute(
                "SELECT appid, arg_max(first_review_day, fetched_at) FROM apps GROUP BY appid"
            ).fetchall()
        )
        stored = dict(
            db.execute(
                "SELECT appid, count(DISTINCT day) FROM review_days GROUP BY appid"
            ).fetchall()
        )
    done = expected = 0
    for appid in appids:
        first = max(start, first_days.get(appid) or start)
        days = max((last - first).days + 1, 0)
        expected += days
        done += min(stored.get(appid, 0), days)
    return done, expected


def finish_run(store: BronzeStore, run: Run, client: SteamClient, games: int) -> None:
    store.append(
        "runs",
        [
            {
                "run_id": run.run_id,
                "command": run.command,
                "started_at": run.started_at,
                "finished_at": utc_now(),
                "games": games,
                "calls": client.calls,
                "throttled": client.throttled,
                "rows_apps": run.rows["apps"],
                "rows_news": run.rows["news"],
                "rows_review_days": run.rows["review_days"],
                "errors": run.errors,
            }
        ],
    )
