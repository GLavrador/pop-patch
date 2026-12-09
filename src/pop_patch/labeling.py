import csv
import re
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path

from pop_patch.annotations import AnnouncementLabel

LABEL_COLUMNS = ["gid", "category", "size", "change_types", "balance_direction", "labeled_at"]
EMBEDS = re.compile(
    r"\[img[^\]]*\].*?\[/img\]|\[previewyoutube[^\]]*\].*?\[/previewyoutube\]"
    r"|\{STEAM_CLAN_IMAGE\}\S*",
    re.S | re.I,
)
BULLET = re.compile(r"\[\*\]|<li[^>]*>", re.I)
BREAK = re.compile(r"\[/?(?:p|h\d|list|olist|br|hr|table|tr)\]|<br\s*/?>|</?(?:p|h\d|ul|ol)>", re.I)
MARKUP = re.compile(r"\[/?[a-z0-9*]+(?:[= ][^\]]*)?\]|<[^>]+>", re.I)
SPACES = re.compile(r"[ \t]+")
BLANK_LINES = re.compile(r"\n\s*\n+")


def display_text(contents: str) -> str:
    text = EMBEDS.sub(" ", contents)
    text = BULLET.sub("\n- ", BREAK.sub("\n", text))
    text = SPACES.sub(" ", MARKUP.sub(" ", text))
    lines = [line.strip() for line in text.splitlines()]
    return BLANK_LINES.sub("\n\n", "\n".join(lines)).strip()


@dataclass(frozen=True)
class SampleItem:
    gid: str
    appid: int
    game: str
    published_day: str
    title: str


def load_sample(path: Path) -> list[SampleItem]:
    with path.open(encoding="utf-8", newline="") as file:
        return [
            SampleItem(
                gid=row["gid"],
                appid=int(row["appid"]),
                game=row["game"],
                published_day=row["published_day"],
                title=row["title"],
            )
            for row in csv.DictReader(file)
        ]


def read_label_rows(path: Path) -> dict[str, dict[str, str]]:
    if not path.exists():
        return {}
    with path.open(encoding="utf-8", newline="") as file:
        return {row["gid"]: row for row in csv.DictReader(file)}


def parse_label(row: dict[str, str]) -> AnnouncementLabel:
    return AnnouncementLabel(
        category=row["category"],
        size=row["size"] or None,
        change_types=[change for change in row["change_types"].split(";") if change],
        balance_direction=row["balance_direction"] or None,
    )


def save_label(path: Path, gid: str, label: AnnouncementLabel, order: list[str]) -> None:
    rows = read_label_rows(path)
    rows[gid] = {
        "gid": gid,
        "category": label.category,
        "size": label.size or "",
        "change_types": ";".join(label.change_types),
        "balance_direction": label.balance_direction or "",
        "labeled_at": datetime.now(UTC).isoformat(timespec="seconds"),
    }
    position = {gid: index for index, gid in enumerate(order)}
    ordered = sorted(rows.values(), key=lambda row: position.get(row["gid"], len(order)))
    path.parent.mkdir(parents=True, exist_ok=True)
    with path.open("w", encoding="utf-8", newline="") as file:
        writer = csv.DictWriter(file, fieldnames=LABEL_COLUMNS, lineterminator="\n")
        writer.writeheader()
        writer.writerows(ordered)
