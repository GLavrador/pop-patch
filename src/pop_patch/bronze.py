import os
import uuid
from datetime import UTC, datetime
from pathlib import Path
from typing import Protocol

import duckdb
import pyarrow as pa
import pyarrow.parquet as pq

TIMESTAMP = pa.timestamp("us", tz="UTC")
STAMP = [("run_id", pa.string()), ("fetched_at", TIMESTAMP)]

SCHEMAS = {
    "apps": pa.schema(
        [
            ("appid", pa.int64()),
            ("name", pa.string()),
            ("type", pa.string()),
            ("is_free", pa.bool_()),
            ("coming_soon", pa.bool_()),
            ("release_date_text", pa.string()),
            ("release_date", pa.date32()),
            ("genres", pa.list_(pa.string())),
            ("categories", pa.list_(pa.string())),
            ("first_review_day", pa.date32()),
            *STAMP,
        ]
    ),
    "news": pa.schema(
        [
            ("gid", pa.string()),
            ("appid", pa.int64()),
            ("title", pa.string()),
            ("url", pa.string()),
            ("is_external_url", pa.bool_()),
            ("contents", pa.string()),
            ("feedlabel", pa.string()),
            ("feedname", pa.string()),
            ("feed_type", pa.int64()),
            ("date", TIMESTAMP),
            ("tags", pa.list_(pa.string())),
            *STAMP,
        ]
    ),
    "review_days": pa.schema(
        [
            ("appid", pa.int64()),
            ("day", pa.date32()),
            ("positive", pa.int64()),
            ("negative", pa.int64()),
            ("total", pa.int64()),
            *STAMP,
        ]
    ),
    "llm_labels": pa.schema(
        [
            ("gid", pa.string()),
            ("model", pa.string()),
            ("prompt_version", pa.string()),
            ("text_hash", pa.string()),
            ("truncated", pa.bool_()),
            ("category", pa.string()),
            ("size", pa.string()),
            ("change_types", pa.list_(pa.string())),
            ("balance_direction", pa.string()),
            ("evidence", pa.string()),
            ("input_tokens", pa.int64()),
            ("output_tokens", pa.int64()),
            ("stop_reason", pa.string()),
            ("error", pa.string()),
            ("batch_id", pa.string()),
            *STAMP,
        ]
    ),
    "runs": pa.schema(
        [
            ("run_id", pa.string()),
            ("command", pa.string()),
            ("started_at", TIMESTAMP),
            ("finished_at", TIMESTAMP),
            ("games", pa.int64()),
            ("calls", pa.int64()),
            ("throttled", pa.int64()),
            ("rows_apps", pa.int64()),
            ("rows_news", pa.int64()),
            ("rows_review_days", pa.int64()),
            ("errors", pa.list_(pa.string())),
        ]
    ),
}


class BronzeStore(Protocol):
    def append(self, source: str, rows: list[dict]) -> int: ...

    def connect(self) -> duckdb.DuckDBPyConnection: ...


class ParquetBronze:
    def __init__(self, root: Path) -> None:
        self.root = root

    def append(self, source: str, rows: list[dict]) -> int:
        if not rows:
            return 0
        folder = self.root / source / f"ingest_date={datetime.now(UTC):%Y-%m-%d}"
        folder.mkdir(parents=True, exist_ok=True)
        table = pa.Table.from_pylist(rows, schema=SCHEMAS[source])
        path = folder / f"{uuid.uuid4().hex}.parquet"
        partial = path.with_suffix(".partial")
        pq.write_table(table, partial)
        os.replace(partial, path)
        return len(rows)

    def connect(self) -> duckdb.DuckDBPyConnection:
        connection = duckdb.connect()
        for source, schema in SCHEMAS.items():
            folder = self.root / source
            if any(folder.rglob("*.parquet")):
                pattern = (folder / "**" / "*.parquet").as_posix()
                connection.execute(
                    f"CREATE VIEW {source} AS SELECT * FROM read_parquet('{pattern}', "
                    "hive_partitioning = true, union_by_name = true)"
                )
            else:
                connection.register(source, pa.Table.from_pylist([], schema=schema))
        return connection
