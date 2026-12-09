import csv
from pathlib import Path

import duckdb
import pandas as pd
from common import SPIKE_DOCS, dataset_glob, markdown_table, now, spike_games
from text import BBCODE, HTML, PATCH_TITLE, clean_text

SINCE = pd.Timestamp("2023-01-01", tz="UTC")
SHORT = 200
SAMPLE_SIZE = 30
LABELS = Path(__file__).with_name("news_sample_labels.csv")


def load_news() -> pd.DataFrame:
    frame = duckdb.sql(
        f"SELECT * FROM read_parquet('{dataset_glob('news')}') "
        "QUALIFY row_number() OVER (PARTITION BY gid ORDER BY fetched_at DESC) = 1 "
        "ORDER BY gid"
    ).df()
    names = {int(game["appid"]): game["name"] for game in spike_games()}
    frame["date"] = frame["date"].dt.tz_convert("UTC")
    frame["game"] = frame["appid"].map(names)
    frame["clean"] = frame["contents"].map(clean_text)
    frame["clean_length"] = frame["clean"].str.len()
    frame["has_bbcode"] = frame["contents"].str.contains(BBCODE)
    frame["has_html"] = frame["contents"].str.contains(HTML)
    frame["patch_tag"] = frame["tags"].map(lambda tags: "patchnotes" in list(tags))
    frame["patch_title"] = frame["title"].str.contains(PATCH_TITLE)
    frame["heuristic_patch"] = frame["patch_tag"] | frame["patch_title"]
    return frame


def pct(value: float) -> str:
    return "-" if pd.isna(value) else f"{value:.0%}"


def cell(text: str, limit: int) -> str:
    text = text.replace("|", "\\|")
    return text if len(text) <= limit else text[: limit - 1] + "…"


def per_game(frame: pd.DataFrame) -> list[list[object]]:
    rows = []
    for game, group in frame.groupby("game", sort=False):
        recent = group[group["date"] >= SINCE]
        rows.append(
            [
                game,
                len(group),
                group["date"].min().date(),
                len(recent),
                pct(recent["patch_tag"].mean()),
                pct(recent["heuristic_patch"].mean()),
                int(recent["clean_length"].median()) if len(recent) else "-",
                pct((recent["clean_length"] < SHORT).mean()),
            ]
        )
    return rows


def overview(recent: pd.DataFrame) -> list[str]:
    tag, title = recent["patch_tag"], recent["patch_title"]
    return [
        f"- {len(recent)} announcements since 2023-01-01.",
        f"- Markup: {pct(recent['has_bbcode'].mean())} use BBCode, "
        f"{pct(recent['has_html'].mean())} use HTML.",
        f"- Text after cleaning: {pct((recent['clean_length'] < SHORT).mean())} under {SHORT} "
        f"characters, {pct((recent['clean_length'] == 0).mean())} empty, median "
        f"{int(recent['clean_length'].median())} characters.",
        f"- `patchnotes` tag versus title rules: both {int((tag & title).sum())}, tag only "
        f"{int((tag & ~title).sum())}, title only {int((~tag & title).sum())}, neither "
        f"{int((~tag & ~title).sum())}.",
    ]


def read_labels() -> dict[str, str]:
    if not LABELS.exists():
        return {}
    with LABELS.open(encoding="utf-8", newline="") as file:
        return {row["gid"]: row["is_patch"] for row in csv.DictReader(file) if row["is_patch"]}


def write_label_template(sample: pd.DataFrame) -> None:
    if LABELS.exists():
        return
    with LABELS.open("w", encoding="utf-8", newline="") as file:
        writer = csv.writer(file, lineterminator="\n")
        writer.writerow(["gid", "game", "date", "title", "text_start", "is_patch"])
        for row in sample.itertuples():
            writer.writerow([row.gid, row.game, row.date.date(), row.title, row.clean[:160], ""])


def label_metrics(sample: pd.DataFrame, labels: dict[str, str]) -> list[str]:
    labeled = sample[sample["gid"].isin(labels)]
    if labeled.empty:
        return ["Not labeled yet."]
    truth = labeled["gid"].map(labels).eq("yes")
    lines = [f"{int(truth.sum())} of {len(labeled)} sampled announcements are patches."]
    for name, predicted in (
        ("`patchnotes` tag", labeled["patch_tag"]),
        ("Heuristic", labeled["heuristic_patch"]),
    ):
        hits = int((predicted & truth).sum())
        false_alarms = int((predicted & ~truth).sum())
        misses = int((~predicted & truth).sum())
        precision = hits / (hits + false_alarms) if hits + false_alarms else float("nan")
        recall = hits / (hits + misses) if hits + misses else float("nan")
        lines.append(
            f"- {name}: precision {pct(precision)}, recall {pct(recall)} "
            f"({hits} hits, {false_alarms} false alarms, {misses} misses)."
        )
    return lines


def sample_rows(sample: pd.DataFrame, labels: dict[str, str]) -> list[list[object]]:
    return [
        [
            row.game,
            row.date.date(),
            cell(row.title, 70),
            "yes" if row.patch_tag else "no",
            "yes" if row.heuristic_patch else "no",
            labels.get(row.gid, ""),
        ]
        for row in sample.itertuples()
    ]


def main() -> None:
    frame = load_news()
    recent = frame[frame["date"] >= SINCE]
    sample = recent.sample(n=min(SAMPLE_SIZE, len(recent)), random_state=7).sort_values("date")
    write_label_template(sample)
    labels = read_labels()
    lines = [
        "# News quality",
        "",
        "Official announcements only (`steam_community_announcements`), full history of the 10 "
        f"spike games, fetched on {now():%Y-%m-%d}. Text is measured after stripping BBCode, "
        "HTML and image or video embeds. The heuristic marks a patch when the post has the "
        "`patchnotes` tag or its title mentions a patch, hotfix, update, fixes or a version "
        "number.",
        "",
        "## Per game",
        "",
        markdown_table(
            [
                "Game",
                "Announcements",
                "Oldest",
                "Since 2023",
                "`patchnotes` tag",
                "Heuristic patch",
                "Median text",
                f"Under {SHORT} chars",
            ],
            per_game(frame),
        ),
        "",
        "## Since 2023, all games",
        "",
        *overview(recent),
        "",
        f"## Manual check of {SAMPLE_SIZE} random announcements since 2023",
        "",
        "Read by the agent from the title and opening text; labels live in "
        "`spikes/news_sample_labels.csv`. A patch is a post that ships or documents a change "
        "to the game; previews, dev blogs, streams, events and giveaways are not.",
        "",
        *label_metrics(sample, labels),
        "",
        markdown_table(
            ["Game", "Date", "Title", "Tag", "Heuristic", "Patch (manual)"],
            sample_rows(sample, labels),
        ),
        "",
    ]
    SPIKE_DOCS.mkdir(parents=True, exist_ok=True)
    (SPIKE_DOCS / "news-quality.md").write_text("\n".join(lines), encoding="utf-8", newline="\n")


if __name__ == "__main__":
    main()
