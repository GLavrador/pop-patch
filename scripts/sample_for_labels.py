import csv
import hashlib
import os
from collections import Counter
from pathlib import Path

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

REPO = Path(__file__).resolve().parents[1]
WAREHOUSE = REPO / "data" / "pop_patch.duckdb"
SAMPLE = REPO / "eval" / "sample.csv"
TEXTS = REPO / "data" / "labels" / "texts.parquet"
PER_STRATUM = 75
PER_GAME = 2
SEED = "pop-patch-labels-v1"


def shuffle_key(gid: str) -> str:
    return hashlib.sha256(f"{SEED}:{gid}".encode()).hexdigest()


def pick(rows: list[dict], limit: int) -> list[dict]:
    taken: list[dict] = []
    per_game: Counter[int] = Counter()
    for row in sorted(rows, key=lambda row: shuffle_key(row["gid"])):
        if per_game[row["appid"]] < PER_GAME:
            taken.append(row)
            per_game[row["appid"]] += 1
        if len(taken) == limit:
            break
    return taken


def main() -> None:
    if SAMPLE.exists():
        raise SystemExit(f"{SAMPLE} already exists: the sample is fixed once labeling starts")
    os.chdir(REPO)
    with duckdb.connect(str(WAREHOUSE), read_only=True) as db:
        cursor = db.execute(
            """
            select
                news.gid,
                news.appid,
                games.name as game,
                cast(news.published_day as varchar) as published_day,
                news.title,
                raw.contents,
                news.has_patchnotes_tag or news.title_looks_like_patch as looks_like_patch
            from stg_news as news
            inner join games using (appid)
            inner join (
                select gid, contents
                from read_parquet(
                    'data/bronze/news/**/*.parquet', hive_partitioning = true, union_by_name = true
                )
                qualify row_number() over (partition by gid order by fetched_at desc) = 1
            ) as raw using (gid)
            where news.published_day >= date '2023-01-01'
            """
        )
        columns = [column[0] for column in cursor.description]
        rows = [dict(zip(columns, values, strict=True)) for values in cursor.fetchall()]
    sample = pick([row for row in rows if row["looks_like_patch"]], PER_STRATUM)
    sample += pick([row for row in rows if not row["looks_like_patch"]], PER_STRATUM)
    sample.sort(key=lambda row: shuffle_key(row["gid"]))
    SAMPLE.parent.mkdir(parents=True, exist_ok=True)
    with SAMPLE.open("w", encoding="utf-8", newline="") as file:
        fields = ["gid", "appid", "game", "published_day", "title"]
        writer = csv.DictWriter(file, fieldnames=fields, extrasaction="ignore", lineterminator="\n")
        writer.writeheader()
        writer.writerows(sample)
    TEXTS.parent.mkdir(parents=True, exist_ok=True)
    pq.write_table(
        pa.table(
            {
                "gid": [row["gid"] for row in sample],
                "contents": [row["contents"] for row in sample],
            }
        ),
        TEXTS,
    )
    print(f"{len(sample)} announcements from {len({row['appid'] for row in sample})} games")


if __name__ == "__main__":
    main()
