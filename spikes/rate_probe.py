import time
from collections.abc import Iterator
from datetime import date, timedelta
from itertools import count, cycle
from typing import Protocol

import httpx
from common import SPIKE_DOCS, fetched_days, now, spike_games, write_part

from pop_patch.steam.http import RetryableStatusError, SteamClient
from pop_patch.steam.news import ANNOUNCEMENTS_FEED, NEWS_URL
from pop_patch.steam.reviews import fetch_daily_count

RATES = (0.5, 1.0, 2.0)
STAGE_SECONDS = 180
COOLDOWN_SECONDS = 60
MAX_THROTTLED_SHARE = 0.05


class Call(Protocol):
    def __call__(self, client: SteamClient) -> None: ...

    def flush(self) -> None: ...


class ReviewCalls:
    def __init__(self) -> None:
        self.rows: list[dict] = []
        self.pending = self._pending_days()

    def _pending_days(self) -> Iterator[tuple[int, date]]:
        appids = [int(game["appid"]) for game in spike_games()]
        done = fetched_days()
        yesterday = date.today() - timedelta(days=1)
        for offset in count():
            day = yesterday - timedelta(days=offset)
            for appid in appids:
                if (appid, day) not in done:
                    yield appid, day

    def __call__(self, client: SteamClient) -> None:
        appid, day = next(self.pending)
        self.rows.append(fetch_daily_count(client, appid, day).model_dump() | {"fetched_at": now()})
        if len(self.rows) >= 100:
            self.flush()

    def flush(self) -> None:
        write_part("review_daily", self.rows)
        self.rows = []


class NewsCalls:
    def __init__(self) -> None:
        self.appids = cycle([int(game["appid"]) for game in spike_games()])
        self.offsets = count()
        self.start = int(time.time())

    def __call__(self, client: SteamClient) -> None:
        params = {
            "appid": next(self.appids),
            "count": 10,
            "maxlength": 1,
            "feeds": ANNOUNCEMENTS_FEED,
            "enddate": self.start - next(self.offsets) * 3 * 86400,
        }
        client.get_json(NEWS_URL, params)

    def flush(self) -> None:
        pass


def run_stage(rate: float, call: Call) -> dict:
    ok = throttled = failed = 0
    started = time.monotonic()
    with SteamClient(rate_per_second=rate, max_attempts=1) as client:
        while time.monotonic() - started < STAGE_SECONDS:
            try:
                call(client)
                ok += 1
            except RetryableStatusError as error:
                if error.response.status_code == 429:
                    throttled += 1
                else:
                    failed += 1
            except (httpx.HTTPError, KeyError, ValueError):
                failed += 1
    elapsed = time.monotonic() - started
    calls = ok + throttled + failed
    return {
        "rate": rate,
        "calls": calls,
        "ok": ok,
        "throttled": throttled,
        "failed": failed,
        "achieved": calls / elapsed,
        "throttled_share": throttled / calls if calls else 0.0,
    }


def probe(name: str, call: Call) -> list[dict]:
    stages: list[dict] = []
    for rate in RATES:
        if stages:
            time.sleep(COOLDOWN_SECONDS)
        stage = run_stage(rate, call)
        stages.append(stage)
        print(name, stage, flush=True)
        if stage["throttled_share"] > MAX_THROTTLED_SHARE:
            break
    call.flush()
    return stages


def sustainable(stages: list[dict]) -> float | None:
    clean = [stage["rate"] for stage in stages if stage["throttled_share"] <= MAX_THROTTLED_SHARE]
    return max(clean) if clean else None


def report(results: dict[str, list[dict]], started_at: str) -> str:
    lines = [
        "# Rate limits without a key",
        "",
        f"Measured on {started_at} UTC from a home connection. Each stage ran {STAGE_SECONDS} s "
        f"with no retries, {COOLDOWN_SECONDS} s apart, and the ramp stops once more than "
        f"{MAX_THROTTLED_SHARE:.0%} of calls get HTTP 429. Review calls ask for a different "
        "game-day every time, so the 10-minute response cache does not inflate the numbers.",
        "",
        "| Endpoint | Target req/s | Achieved req/s | Calls | OK | 429 | Other errors |",
        "|---|---|---|---|---|---|---|",
    ]
    for name, stages in results.items():
        for stage in stages:
            lines.append(
                f"| {name} | {stage['rate']} | {stage['achieved']:.2f} | {stage['calls']} | "
                f"{stage['ok']} | {stage['throttled']} | {stage['failed']} |"
            )
    lines += ["", "## Verdict", ""]
    for name, stages in results.items():
        rate = sustainable(stages)
        verdict = f"{rate} req/s without throttling" if rate else "throttled at every tested rate"
        lines.append(f"- {name}: {verdict}.")
    lines += [
        "",
        "Three-minute stages cannot rule out hourly or daily quotas, so the pipeline keeps "
        "1 req/s (at most 86,400 calls a day, under the 100,000 in the terms) and the client "
        "still backs off on any 429.",
    ]
    return "\n".join(lines) + "\n"


def main() -> None:
    started_at = f"{now():%Y-%m-%d %H:%M}"
    reviews = probe("GetAppReviews", ReviewCalls())
    time.sleep(COOLDOWN_SECONDS)
    news = probe("GetNewsForApp", NewsCalls())
    SPIKE_DOCS.mkdir(parents=True, exist_ok=True)
    text = report({"GetAppReviews": reviews, "GetNewsForApp": news}, started_at)
    (SPIKE_DOCS / "rate-limits.md").write_text(text, encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
