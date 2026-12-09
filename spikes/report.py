from dataclasses import dataclass

import duckdb
import matplotlib.pyplot as plt
import pandas as pd
from common import SPIKE_DOCS, dataset_glob, markdown_table, spike_games
from matplotlib.ticker import FuncFormatter, PercentFormatter
from text import looks_like_patch

SERIES = "#257de0"
VOLUME = "#84b9f3"
INK = "#191919"
INK_SECONDARY = "#666666"
TICK = "#9c9c9c"
GRID = "#e7e7e7"
AXIS = "#c2c2c2"
WINDOW = 14
CLEAR_SHIFT = 10.0
CLEAR_VOLUME = 2.0


@dataclass
class Event:
    appid: int
    label: str
    title_pattern: str
    window: tuple[str, str]
    expected: str
    exploratory: bool = False


EVENTS = [
    Event(
        553850,
        "PSN account requirement",
        r"PSN|PlayStation|Account Linking",
        ("2024-05-01", "2024-05-15"),
        "down",
    ),
    Event(
        553850,
        "Escalation of Freedom",
        r"Escalation of Freedom",
        ("2024-07-25", "2024-08-15"),
        "up",
    ),
    Event(
        553850,
        "Patch 1.001.100",
        r"1\.001\.100",
        ("2024-09-10", "2024-09-25"),
        "up",
        exploratory=True,
    ),
    Event(553850, "Anti-cheat change", r"anti-cheat", ("2026-10-01", "2026-10-31"), "down"),
    Event(1091500, "Update 2.0", r"\b2\.0\b", ("2023-09-15", "2023-09-30"), "up"),
    Event(
        2694490,
        "0.2.0 Dawn of the Hunt",
        r"0\.2\.0|Dawn of the Hunt",
        ("2025-03-25", "2025-04-15"),
        "down",
    ),
    Event(377160, "Next-gen update", r"next.?gen", ("2024-04-20", "2024-05-05"), "down"),
    Event(413150, "Update 1.6", r"\b1\.6\b", ("2024-03-10", "2024-03-31"), "volume"),
    Event(2183900, "Patch 4.0", r"\b4\.0\b", ("2024-10-01", "2024-10-31"), "down"),
    Event(594650, "Hunt: Showdown 1896", r"1896", ("2024-08-01", "2024-08-31"), "down"),
]


def latest(dataset: str, key: str) -> pd.DataFrame:
    return duckdb.sql(
        f"SELECT * FROM read_parquet('{dataset_glob(dataset)}') "
        f"QUALIFY row_number() OVER (PARTITION BY {key} ORDER BY fetched_at DESC) = 1"
    ).df()


def load() -> tuple[pd.DataFrame, pd.DataFrame]:
    daily = latest("review_daily", "appid, day")
    daily["day"] = pd.to_datetime(daily["day"])
    news = latest("news", "gid")
    news["day"] = news["date"].dt.tz_convert(None).dt.normalize()
    news["patch"] = [
        looks_like_patch(title, list(tags))
        for title, tags in zip(news["title"], news["tags"], strict=True)
    ]
    return daily, news


def weekly(daily: pd.DataFrame, appid: int) -> pd.DataFrame:
    days = daily[daily["appid"] == appid].set_index("day").sort_index()
    weeks = days[["positive", "total"]].resample("W-MON", label="left", closed="left").sum()
    weeks["share"] = weeks["positive"] / weeks["total"].where(weeks["total"] > 0)
    return weeks


def event_day(event: Event, news: pd.DataFrame) -> pd.Timestamp | None:
    start, end = (pd.Timestamp(value) for value in event.window)
    candidates = news[
        (news["appid"] == event.appid)
        & news["day"].between(start, end)
        & news["title"].str.contains(event.title_pattern, case=False, regex=True)
    ]
    return candidates["day"].min() if len(candidates) else None


def shift(daily: pd.DataFrame, appid: int, day: pd.Timestamp) -> dict | None:
    days = daily[daily["appid"] == appid].set_index("day").sort_index()
    before = days.loc[day - pd.Timedelta(days=WINDOW) : day - pd.Timedelta(days=1)]
    after = days.loc[day : day + pd.Timedelta(days=WINDOW - 1)]
    if before["total"].sum() == 0 or after["total"].sum() == 0:
        return None
    share_before = before["positive"].sum() / before["total"].sum()
    share_after = after["positive"].sum() / after["total"].sum()
    return {
        "before": share_before,
        "after": share_after,
        "delta": (share_after - share_before) * 100,
        "volume": after["total"].sum() / before["total"].sum(),
    }


def visible(expected: str, result: dict) -> bool:
    if expected == "down":
        return result["delta"] <= -CLEAR_SHIFT
    if expected == "up":
        return result["delta"] >= CLEAR_SHIFT
    return result["volume"] >= CLEAR_VOLUME


def compact(value: float, _position: float) -> str:
    if value >= 1_000_000:
        return f"{value / 1_000_000:.1f}M".replace(".0M", "M")
    if value >= 10_000:
        return f"{value / 1_000:.0f}K"
    return f"{value:,.0f}"


def style(axis: plt.Axes) -> None:
    axis.spines[["top", "right"]].set_visible(False)
    axis.spines[["left", "bottom"]].set_color(AXIS)
    axis.tick_params(colors=INK_SECONDARY, labelsize=9, length=0)
    axis.grid(axis="y", color=GRID, linewidth=1)
    axis.set_axisbelow(True)


def game_chart(
    name: str, weeks: pd.DataFrame, patches: pd.Series, events: list[tuple]
) -> plt.Figure:
    figure, (share, volume) = plt.subplots(
        2,
        1,
        figsize=(10, 4.6),
        sharex=True,
        gridspec_kw={"height_ratios": [3, 1.3], "hspace": 0.12},
    )
    share.plot(weeks.index, weeks["share"] * 100, color=SERIES, linewidth=2, solid_capstyle="round")
    share.vlines(patches, 0, 4, color=TICK, linewidth=1)
    share.set_ylim(0, 100)
    share.yaxis.set_major_formatter(PercentFormatter(100))
    events = sorted(events)
    share.set_title(
        name, loc="left", fontsize=12, fontweight="bold", color=INK, pad=34 if events else 22
    )
    share.text(
        0,
        1.10 if events else 1.04,
        "Weekly share of positive reviews · ticks mark announcements that look like patches",
        transform=share.transAxes,
        fontsize=9,
        color=INK_SECONDARY,
    )
    if events:
        key = "   ".join(f"{number} {label}" for number, (_, label) in enumerate(events, 1))
        share.text(0, 1.035, key, transform=share.transAxes, fontsize=9, color=INK)
    volume.bar(weeks.index, weeks["total"], width=5, align="edge", color=VOLUME)
    volume.yaxis.set_major_formatter(FuncFormatter(compact))
    volume.set_ylabel("Reviews per week", fontsize=9, color=INK_SECONDARY)
    for number, (day, _label) in enumerate(events, 1):
        for axis in (share, volume):
            axis.axvline(day, color=INK, linewidth=1, alpha=0.6)
        share.annotate(
            str(number),
            xy=(day, 100),
            xytext=(3, -1),
            textcoords="offset points",
            va="top",
            fontsize=8.5,
            color=INK,
        )
    for axis in (share, volume):
        style(axis)
    return figure


def overview_chart(daily: pd.DataFrame, found: dict[int, list[tuple]]) -> plt.Figure:
    games = spike_games()
    figure, axes = plt.subplots(5, 2, figsize=(12, 13), sharex=True, sharey=True)
    for axis, game in zip(axes.flat, games, strict=True):
        weeks = weekly(daily, int(game["appid"]))
        axis.plot(weeks.index, weeks["share"] * 100, color=SERIES, linewidth=1.6)
        for day, _label in found.get(int(game["appid"]), []):
            axis.axvline(day, color=INK, linewidth=1, alpha=0.6)
        axis.set_title(game["name"], loc="left", fontsize=10, fontweight="bold", color=INK)
        axis.set_ylim(0, 100)
        axis.yaxis.set_major_formatter(PercentFormatter(100))
        style(axis)
    figure.suptitle(
        "Weekly share of positive reviews since 2023 · lines mark the events under test",
        x=0.01,
        ha="left",
        fontsize=11,
        color=INK_SECONDARY,
    )
    figure.tight_layout(rect=(0, 0, 1, 0.98))
    return figure


def main() -> None:
    plt.switch_backend("agg")
    plt.rcParams["font.family"] = ["Segoe UI", "DejaVu Sans"]
    daily, news = load()
    names = {int(game["appid"]): game["name"] for game in spike_games()}
    found: dict[int, list[tuple]] = {}
    rows = []
    confirmed = 0
    for event in EVENTS:
        label = f"{event.label} (exploratory)" if event.exploratory else event.label
        day = event_day(event, news)
        result = shift(daily, event.appid, day) if day is not None else None
        if day is not None:
            found.setdefault(event.appid, []).append((day, event.label))
        if result is None:
            date_text = "not found" if day is None else day.date()
            rows.append([names[event.appid], label, date_text, event.expected, *["-"] * 4, "no"])
            continue
        clear = visible(event.expected, result)
        confirmed += clear and not event.exploratory
        rows.append(
            [
                names[event.appid],
                label,
                day.date(),
                event.expected,
                f"{result['before']:.0%}",
                f"{result['after']:.0%}",
                f"{result['delta']:+.1f}",
                f"{result['volume']:.1f}x",
                "yes" if clear else "no",
            ]
        )
    hypotheses = sum(not event.exploratory for event in EVENTS)
    charts = SPIKE_DOCS / "charts"
    charts.mkdir(parents=True, exist_ok=True)
    for appid, name in names.items():
        start = daily.loc[daily["appid"] == appid, "day"].min()
        patches = news.loc[(news["appid"] == appid) & news["patch"] & (news["day"] >= start), "day"]
        figure = game_chart(name, weekly(daily, appid), patches, found.get(appid, []))
        figure.savefig(charts / f"{appid}.png", dpi=150, bbox_inches="tight", facecolor="white")
        plt.close(figure)
    figure = overview_chart(daily, found)
    figure.savefig(charts / "overview.png", dpi=130, bbox_inches="tight", facecolor="white")
    plt.close(figure)
    lines = [
        "# Events under test",
        "",
        f"Each event date is the first matching announcement in the window from the hypothesis. "
        f"Share of positive reviews {WINDOW} days before versus the {WINDOW} days from the event; "
        f"a change counts as clear at {CLEAR_SHIFT:.0f} points in the expected direction, or "
        f"{CLEAR_VOLUME:.0f}x the volume for a volume event. Exploratory events were added after "
        "looking at the data and do not count toward the go criterion.",
        "",
        markdown_table(
            ["Game", "Event", "Date", "Expected", "Before", "After", "Points", "Volume", "Clear"],
            rows,
        ),
        "",
        f"{confirmed} of {hypotheses} hypotheses show a clear change.",
        "",
        "![Overview](charts/overview.png)",
        "",
        *[line for appid, name in names.items() for line in (f"![{name}](charts/{appid}.png)", "")],
    ]
    (SPIKE_DOCS / "events.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
