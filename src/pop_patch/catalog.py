import csv
from dataclasses import dataclass
from pathlib import Path


@dataclass(frozen=True)
class Game:
    appid: int
    name: str
    cohort: str


def load_catalog(path: Path) -> list[Game]:
    with path.open(encoding="utf-8", newline="") as file:
        return [
            Game(appid=int(row["appid"]), name=row["name"], cohort=row["cohort"])
            for row in csv.DictReader(file)
        ]
