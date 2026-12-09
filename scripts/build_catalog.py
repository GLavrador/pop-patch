import csv
import json
from datetime import UTC, date, datetime, timedelta
from pathlib import Path

from pop_patch.collect import FETCH_ERRORS
from pop_patch.steam.http import API_BASE, SteamClient
from pop_patch.steam.news import fetch_news
from pop_patch.steam.reviews import fetch_review_totals
from pop_patch.steam.store import fetch_app_details, fetch_review_histogram

REPO = Path(__file__).resolve().parents[1]
CATALOG = REPO / "catalog" / "games.csv"
CANDIDATES = REPO / "catalog" / "candidates.csv"
CACHE = REPO / "data" / "catalog" / "candidates.json"
REPORT = REPO / "docs" / "catalog.md"
MOST_PLAYED_URL = f"{API_BASE}/ISteamChartsService/GetMostPlayedGames/v1/"

TARGET = 150
MIN_REVIEWS = 5_000
MIN_POSTS = 12
RELEASED_BY = date(2026, 6, 30)
SIGNALS = {
    "Multi-player",
    "Online PvP",
    "Online Co-op",
    "LAN PvP",
    "LAN Co-op",
    "Co-op",
    "PvP",
    "MMO",
    "Massively Multiplayer",
    "Cross-Platform Multiplayer",
    "Early Access",
    "In-App Purchases",
}
REQUESTED = {2767030, 381210, 3053950}
EXCLUDED = {3419430: "a desktop toy", 714010: "an aim trainer"}


def read_rows(path: Path) -> list[dict[str, str]]:
    with path.open(encoding="utf-8", newline="") as file:
        return list(csv.DictReader(file))


def fetch_candidate(client: SteamClient, appid: int, now: datetime) -> dict:
    details = fetch_app_details(client, appid)
    if details is None:
        return {"appid": appid, "name": None}
    totals = fetch_review_totals(client, appid, datetime(2000, 1, 1, tzinfo=UTC), now)
    posts = fetch_news(client, appid, since=now - timedelta(days=365))
    return {
        "appid": appid,
        "name": details.name,
        "type": details.type,
        "coming_soon": details.coming_soon,
        "release_date": details.release_date.isoformat() if details.release_date else None,
        "reviews": totals.total,
        "posts_last_year": len(posts),
        "signals": sorted((set(details.categories) | set(details.genres)) & SIGNALS),
        "first_review_day": first_review_day(client, appid),
    }


def first_review_day(client: SteamClient, appid: int) -> str | None:
    histogram = fetch_review_histogram(client, appid)
    return histogram.start_date.date().isoformat() if histogram else None


def rejection(candidate: dict) -> str | None:
    if candidate["appid"] in EXCLUDED:
        return f"excluded by hand ({EXCLUDED[candidate['appid']]})"
    if candidate.get("error"):
        return "could not be fetched"
    if candidate["name"] is None:
        return "no store page"
    if candidate["type"] != "game":
        return "not a game"
    first = candidate["first_review_day"] or candidate["release_date"]
    if candidate["coming_soon"] or first is None or date.fromisoformat(first) > RELEASED_BY:
        return f"first review after {RELEASED_BY}"
    if candidate["reviews"] < MIN_REVIEWS:
        return f"fewer than {MIN_REVIEWS:,} reviews"
    if candidate["posts_last_year"] < MIN_POSTS:
        return f"fewer than {MIN_POSTS} announcements in the last year"
    if not candidate["signals"]:
        return "no multiplayer, early access or in-game purchase signal"
    return None


def load_cache() -> dict[int, dict]:
    if not CACHE.exists():
        return {}
    return {int(appid): row for appid, row in json.loads(CACHE.read_text("utf-8")).items()}


def save_cache(cache: dict[int, dict]) -> None:
    CACHE.parent.mkdir(parents=True, exist_ok=True)
    CACHE.write_text(json.dumps(cache, indent=1), encoding="utf-8")


def collect(appids: list[int]) -> dict[int, dict]:
    cache = load_cache()
    now = datetime.now(UTC)
    with SteamClient() as client:
        for position, appid in enumerate(appids, 1):
            cached = cache.get(appid)
            if cached and cached.get("error"):
                cached = None
            if cached and (cached.get("name") is None or "first_review_day" in cached):
                continue
            try:
                if cached:
                    cached["first_review_day"] = first_review_day(client, appid)
                else:
                    cache[appid] = fetch_candidate(client, appid, now)
            except FETCH_ERRORS as error:
                cache[appid] = {"appid": appid, "name": None, "error": str(error)}
            save_cache(cache)
            print(f"{position}/{len(appids)} {appid} {cache[appid].get('name')}", flush=True)
    return cache


def table(headers: list[str], rows: list[list[object]]) -> list[str]:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    return lines + ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]


def main() -> None:
    spike = [row for row in read_rows(CATALOG) if row["cohort"] == "spike"]
    curated = [int(row["appid"]) for row in read_rows(CANDIDATES)]
    with SteamClient() as client:
        ranks = client.get_json(MOST_PLAYED_URL)["response"]["ranks"]
    most_played = [int(rank["appid"]) for rank in ranks]
    pinned = [int(row["appid"]) for row in spike] + sorted(REQUESTED)
    appids = list(dict.fromkeys(pinned + curated + most_played))
    found = collect(appids)

    reasons = {appid: rejection(found[appid]) for appid in appids}
    passing = [appid for appid in appids if reasons[appid] is None and appid not in pinned]
    passing.sort(key=lambda appid: found[appid]["reviews"], reverse=True)
    automatic = passing[: TARGET - len(pinned)]
    main_rows = [
        {"appid": appid, "name": found[appid]["name"], "cohort": "main", "hypothesis": ""}
        for appid in sorted(REQUESTED) + automatic
    ]
    main_rows.sort(key=lambda row: row["name"].casefold())
    with CATALOG.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(
            file, fieldnames=["appid", "name", "cohort", "hypothesis"], lineterminator="\n"
        )
        writer.writeheader()
        writer.writerows(spike + main_rows)

    rejected: dict[str, int] = {}
    for appid in appids:
        if reasons[appid] and appid not in pinned:
            rejected[reasons[appid]] = rejected.get(reasons[appid], 0) + 1
    left_out = len(passing) - len(automatic)
    outcome_rows = [
        ["Spike games", len(spike)],
        ["Requested by the project owner", len(REQUESTED)],
        ["Selected by the rules", len(automatic)],
        ["Passed the rules but left out by the 150 cap", left_out],
        *[[f"Rejected: {reason}", count] for reason, count in sorted(rejected.items())],
    ]
    requested_notes = [
        f"- {found[appid]['name']}: "
        + (f"does not meet the rules ({reasons[appid]})." if reasons[appid] else "meets the rules.")
        for appid in sorted(REQUESTED)
    ]
    catalog_rows = [
        [
            found[appid]["name"].replace("|", "\\|"),
            appid,
            cohort,
            f"{found[appid]['reviews']:,}",
            found[appid]["posts_last_year"],
            found[appid]["first_review_day"],
            ", ".join(found[appid]["signals"]) or "-",
        ]
        for appid, cohort in [(int(row["appid"]), row["cohort"]) for row in spike + main_rows]
        if found[appid].get("name")
    ]
    lines = [
        "# Catalog",
        "",
        f"Built on {datetime.now(UTC):%Y-%m-%d} by `scripts/build_catalog.py` from {len(appids)} "
        f"candidates: {len(curated)} in `catalog/candidates.csv`, the {len(most_played)} most "
        "played games on Steam that day, the spike games and the games requested by the project "
        "owner.",
        "",
        f"Rules for the automatic picks: a game, not software, with its first review by "
        f"{RELEASED_BY} (the store release date moves when a game leaves early access), at "
        f"least {MIN_REVIEWS:,} reviews, at least {MIN_POSTS} announcements in the last year and "
        "a multiplayer, early access or in-game purchase signal among its store categories. Games "
        f"that pass are ranked by review count and taken until the catalog holds {TARGET}. "
        "Spike and requested games stay in whatever the rules say.",
        "",
        *table(["Outcome", "Games"], outcome_rows),
        "",
        "## Requested games",
        "",
        *requested_notes,
        "",
        "## Games",
        "",
        *table(
            ["Game", "App id", "Cohort", "Reviews", "Posts last year", "First review", "Signals"],
            catalog_rows,
        ),
        "",
    ]
    REPORT.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    print(f"catalog: {len(spike) + len(main_rows)} games", flush=True)


if __name__ == "__main__":
    main()
