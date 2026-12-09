import csv
from datetime import UTC, date, datetime
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[1]
SPIKE_DATA = REPO / "data" / "spike"
SPIKE_DOCS = REPO / "docs" / "spike"
CATALOG = REPO / "catalog" / "games.csv"


def spike_games() -> list[dict[str, str]]:
    with CATALOG.open(encoding="utf-8", newline="") as file:
        return [row for row in csv.DictReader(file) if row["cohort"] == "spike"]


def now() -> datetime:
    return datetime.now(UTC)


def write_part(dataset: str, rows: list[dict]) -> Path | None:
    if not rows:
        return None
    folder = SPIKE_DATA / dataset
    folder.mkdir(parents=True, exist_ok=True)
    path = folder / f"part-{now():%Y%m%dT%H%M%S%f}.parquet"
    pq.write_table(pa.Table.from_pylist(rows), path)
    return path


def dataset_glob(dataset: str) -> str | None:
    folder = SPIKE_DATA / dataset
    if not any(folder.glob("*.parquet")):
        return None
    return (folder / "*.parquet").as_posix()


def markdown_table(headers: list[str], rows: list[list[object]]) -> str:
    lines = ["| " + " | ".join(headers) + " |", "|" + "---|" * len(headers)]
    lines += ["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows]
    return "\n".join(lines)


def fetched_days(dataset: str = "review_daily") -> set[tuple[int, date]]:
    glob = dataset_glob(dataset)
    if glob is None:
        return set()
    query = f"SELECT DISTINCT appid, day FROM read_parquet('{glob}')"
    return {(appid, day) for appid, day in duckdb.sql(query).fetchall()}
