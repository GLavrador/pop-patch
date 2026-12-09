from datetime import UTC, datetime

from pop_patch.bronze import ParquetBronze

FETCHED_AT = datetime(2024, 1, 2, tzinfo=UTC)


def news_row(gid: str, tags: list[str]) -> dict:
    return {
        "gid": gid,
        "appid": 10,
        "date": datetime(2024, 1, 1, tzinfo=UTC),
        "tags": tags,
        "run_id": "run",
        "fetched_at": FETCHED_AT,
    }


def test_empty_sources_can_be_queried(tmp_path):
    with ParquetBronze(tmp_path).connect() as db:
        assert db.execute("SELECT count(*) FROM review_days").fetchone() == (0,)


def test_rows_keep_their_schema_across_files(tmp_path):
    store = ParquetBronze(tmp_path)

    store.append("news", [news_row("1", [])])
    store.append("news", [news_row("2", ["patchnotes"])])

    with store.connect() as db:
        rows = db.execute("SELECT gid, tags, ingest_date FROM news ORDER BY gid").fetchall()
    assert [(gid, tags) for gid, tags, _ in rows] == [("1", []), ("2", ["patchnotes"])]
    assert all(ingest_date is not None for *_, ingest_date in rows)


def test_append_leaves_no_partial_file(tmp_path):
    ParquetBronze(tmp_path).append("news", [news_row("1", [])])

    assert [path.suffix for path in tmp_path.rglob("*") if path.is_file()] == [".parquet"]


def test_appending_nothing_writes_no_file(tmp_path):
    assert ParquetBronze(tmp_path).append("news", []) == 0
    assert not list(tmp_path.rglob("*.parquet"))
