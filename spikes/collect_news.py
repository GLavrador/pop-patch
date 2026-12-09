import sys

from common import now, spike_games, write_part

from pop_patch.steam.http import SteamClient
from pop_patch.steam.news import fetch_news


def main(rate: float) -> None:
    fetched_at = now()
    with SteamClient(rate_per_second=rate) as client:
        for game in spike_games():
            items = fetch_news(client, int(game["appid"]))
            write_part("news", [item.model_dump() | {"fetched_at": fetched_at} for item in items])
            print(f"{game['name']}: {len(items)} announcements", flush=True)
        print(f"calls={client.calls} throttled={client.throttled}", flush=True)


if __name__ == "__main__":
    main(float(sys.argv[1]) if len(sys.argv) > 1 else 1.0)
