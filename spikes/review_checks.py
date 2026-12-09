import json
from datetime import date, timedelta

import duckdb
import pandas as pd
from common import SPIKE_DOCS, dataset_glob, markdown_table, now, spike_games

from pop_patch.steam.http import SteamClient
from pop_patch.steam.reviews import (
    REVIEWS_URL,
    day_window,
    fetch_review_totals,
    totals_query,
)
from pop_patch.steam.store import fetch_review_histogram

TOLERANCE = 0.02
SMALL_MONTH = 100
HELLDIVERS = 553850
COUNTER_STRIKE = 730
STARDEW = 413150


def load_daily() -> pd.DataFrame:
    frame = duckdb.sql(
        f"SELECT * FROM read_parquet('{dataset_glob('review_daily')}') "
        "QUALIFY row_number() OVER (PARTITION BY appid, day ORDER BY fetched_at DESC) = 1"
    ).df()
    frame["day"] = pd.to_datetime(frame["day"])
    return frame


def pct(value: float) -> str:
    return "-" if pd.isna(value) else f"{value:.1%}"


def complete_months(days: pd.DatetimeIndex) -> list[pd.Period]:
    first, last = days.min(), days.max()
    return [
        month
        for month in pd.period_range(first, last, freq="M")
        if month.start_time >= first and month.end_time.normalize() <= last
    ]


def gap(ours: float, theirs: float) -> float:
    return abs(ours - theirs) / theirs if theirs else float("nan")


def summary(gaps: list[float]) -> list[object]:
    series = pd.Series(gaps, dtype=float).dropna()
    return [pct(series.median()), pct(series.max()), pct((series <= TOLERANCE).mean())]


def monthly_check(client: SteamClient, daily: pd.DataFrame) -> list[list[object]]:
    rows = []
    for game in spike_games():
        appid = int(game["appid"])
        ours = daily[daily["appid"] == appid].set_index("day").sort_index()
        histogram = fetch_review_histogram(client, appid)
        buckets = {
            pd.Period(bucket.date.date(), freq="M"): bucket
            for bucket in (
                histogram.rollups if histogram and histogram.rollup_type == "month" else []
            )
        }
        internal, external = [], []
        months = complete_months(ours.index)
        for month in months:
            start = day_window(month.start_time.date())[0]
            end = day_window(month.end_time.date())[1]
            everything = fetch_review_totals(client, appid, start, end)
            internal.append(gap(ours.loc[str(month), "total"].sum(), everything.total))
            bucket = buckets.get(month)
            if bucket is not None:
                steam_only = fetch_review_totals(client, appid, start, end, purchase_type=0)
                store = bucket.recommendations_up + bucket.recommendations_down
                external.append(gap(steam_only.total, store))
        rows.append(
            [game["name"], len(months), *summary(internal), len(external), *summary(external)]
        )
    return rows


def compare_totals(
    client: SteamClient, daily: pd.DataFrame, appid: int, days: list[date], **options: object
) -> list[object]:
    ours = daily[(daily["appid"] == appid) & daily["day"].isin(pd.to_datetime(days))]
    theirs = [fetch_review_totals(client, appid, *day_window(day), **options) for day in days]
    stored_total = int(ours["total"].sum())
    stored_negative = int(ours["negative"].sum())
    other_total = sum(item.total for item in theirs)
    other_negative = sum(item.negative for item in theirs)
    return [stored_total, other_total, stored_negative, other_negative]


def creation_check(client: SteamClient, appid: int, day: date) -> list[object]:
    start, end = day_window(day)
    query = totals_query(appid, start, end) | {"num_per_page": 100}
    payload = client.get_json(REVIEWS_URL, {"input_json": json.dumps(query)})
    reviews = payload["response"].get("reviews", [])
    low, high = int(start.timestamp()), int(end.timestamp())
    created = sum(low <= review["timestamp_created"] <= high for review in reviews)
    updated_outside = sum(not low <= review["timestamp_updated"] <= high for review in reviews)
    return [len(reviews), created, updated_outside]


def monthly_volume(daily: pd.DataFrame) -> list[str]:
    months = daily.groupby(["appid", daily["day"].dt.to_period("M")])
    totals = months["total"].sum()
    days = months["day"].count()
    small = totals <= SMALL_MONTH
    saved = int((days[small] - 1).sum())
    return [
        f"- {len(totals)} game-months; {pct(small.mean())} have at most {SMALL_MONTH} reviews.",
        f"- Reading those months with one paginated call instead of one call per day saves "
        f"{saved} of {int(days.sum())} calls ({pct(saved / days.sum())}).",
        f"- {pct((daily['total'] == 0).mean())} of game-days have no review at all.",
    ]


def main() -> None:
    daily = load_daily()
    yesterday = daily["day"].max().date()
    last_week = [yesterday - timedelta(days=n) for n in range(7)]
    bombing = [date(2024, 5, 1) + timedelta(days=n) for n in range(10)]
    with SteamClient(rate_per_second=2.0) as client:
        monthly_rows = monthly_check(client, daily)
        purchase_rows = [
            [name, *compare_totals(client, daily, appid, last_week, purchase_type=0)]
            for name, appid in (("Counter-Strike 2", COUNTER_STRIKE), ("Helldivers 2", HELLDIVERS))
        ]
        offtopic_row = compare_totals(
            client, daily, HELLDIVERS, bombing, filter_offtopic_activity=True
        )
        creation_rows = [
            [name, day, *creation_check(client, appid, day)]
            for name, appid, day in (
                ("Helldivers 2", HELLDIVERS, date(2024, 5, 4)),
                ("Counter-Strike 2", COUNTER_STRIKE, yesterday - timedelta(days=7)),
                ("Stardew Valley", STARDEW, date(2024, 3, 20)),
            )
        ]
    coverage = daily.groupby("appid").agg(start=("day", "min"), days=("day", "count"))
    names = {int(game["appid"]): game["name"] for game in spike_games()}
    coverage_rows = [
        [names[appid], row["start"].date(), row["days"]] for appid, row in coverage.iterrows()
    ]
    lines = [
        "# Daily review counts: checks",
        "",
        f"Series: one `GetAppReviews` call per game-day, from 2023-01-01 or the first review to "
        f"{yesterday}, all languages, all purchase types, review bombs included. Checked on "
        f"{now():%Y-%m-%d}.",
        "",
        "## Coverage",
        "",
        markdown_table(["Game", "First day", "Days"], coverage_rows),
        "",
        "## Monthly totals",
        "",
        "Complete months only. Internal: the sum of the daily series against one `GetAppReviews` "
        "call for the whole month, all purchases. Store: the same monthly call restricted to "
        "Steam purchases against the store review histogram, which counts Steam purchases only "
        f"(see the purchase type check below). Within ±{TOLERANCE:.0%} is the go criterion.",
        "",
        markdown_table(
            [
                "Game",
                "Months",
                "Internal median gap",
                "Internal largest gap",
                "Internal within ±2%",
                "Store months",
                "Store median gap",
                "Store largest gap",
                "Store within ±2%",
            ],
            monthly_rows,
        ),
        "",
        "## Purchase type: all (stored) versus Steam purchases only, last 7 days",
        "",
        markdown_table(
            ["Game", "All: total", "Steam only: total", "All: negative", "Steam only: negative"],
            purchase_rows,
        ),
        "",
        "## Review bombs: included (stored) versus Valve's off-topic filter",
        "",
        "Helldivers 2, 2024-05-01 to 2024-05-10.",
        "",
        markdown_table(
            ["Included: total", "Filtered: total", "Included: negative", "Filtered: negative"],
            [offtopic_row],
        ),
        "",
        "## Which date the filter uses",
        "",
        "Up to 100 reviews from one day, read only for their timestamps.",
        "",
        markdown_table(
            ["Game", "Day", "Reviews read", "Created that day", "Edited on another day"],
            creation_rows,
        ),
        "",
        "## Monthly volume",
        "",
        *monthly_volume(daily),
        "",
    ]
    SPIKE_DOCS.mkdir(parents=True, exist_ok=True)
    (SPIKE_DOCS / "review-checks.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
