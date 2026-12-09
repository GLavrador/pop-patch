import sys
from datetime import date, timedelta

from common import fetched_days, now, spike_games, write_part

from pop_patch.steam.http import SteamClient
from pop_patch.steam.reviews import fetch_daily_count
from pop_patch.steam.store import fetch_app_details, fetch_review_histogram

START = date(2023, 1, 1)
BATCH = 250


def first_review_day(client: SteamClient, appid: int) -> date:
    histogram = fetch_review_histogram(client, appid)
    return max(START, histogram.start_date.date()) if histogram else START


def main(rate: float) -> None:
    done = fetched_days()
    yesterday = date.today() - timedelta(days=1)
    with SteamClient(rate_per_second=rate) as client:
        for game in spike_games():
            appid = int(game["appid"])
            details = fetch_app_details(client, appid)
            first = first_review_day(client, appid)
            if details:
                write_part("apps", [details.model_dump() | {"first_review_day": first}])
            days = [first + timedelta(days=n) for n in range((yesterday - first).days + 1)]
            todo = [day for day in days if (appid, day) not in done]
            print(f"{now():%H:%M:%S} {game['name']}: {len(todo)} days from {first}", flush=True)
            rows: list[dict] = []
            for day in todo:
                count = fetch_daily_count(client, appid, day)
                rows.append(count.model_dump() | {"fetched_at": now()})
                if len(rows) >= BATCH:
                    write_part("review_daily", rows)
                    rows = []
                    print(
                        f"{now():%H:%M:%S} {game['name']}: up to {day}, "
                        f"calls={client.calls} throttled={client.throttled}",
                        flush=True,
                    )
            write_part("review_daily", rows)
        print(f"{now():%H:%M:%S} done calls={client.calls} throttled={client.throttled}")


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 1.0)
