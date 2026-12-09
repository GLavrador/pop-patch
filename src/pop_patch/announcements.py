from datetime import date
from pathlib import Path

import pyarrow.parquet as pq

from pop_patch.bronze import BronzeStore
from pop_patch.catalog import load_catalog
from pop_patch.classify import Announcement
from pop_patch.labeling import display_text, load_sample


def evaluation_announcements(sample_path: Path, texts_path: Path) -> list[Announcement]:
    table = pq.read_table(texts_path)
    texts = dict(zip(table["gid"].to_pylist(), table["contents"].to_pylist(), strict=True))
    return [
        Announcement(
            gid=item.gid,
            game=item.game,
            title=item.title,
            text=display_text(texts.get(item.gid) or ""),
        )
        for item in load_sample(sample_path)
    ]


def stored_announcements(store: BronzeStore, catalog_path: Path, since: date) -> list[Announcement]:
    names = {game.appid: game.name for game in load_catalog(catalog_path)}
    with store.connect() as db:
        rows = db.execute(
            'SELECT gid, appid, title, contents FROM news WHERE "date" >= ? '
            "QUALIFY row_number() OVER (PARTITION BY gid ORDER BY fetched_at DESC) = 1",
            [since],
        ).fetchall()
    return [
        Announcement(gid=gid, game=names[appid], title=title, text=display_text(contents or ""))
        for gid, appid, title, contents in rows
        if appid in names
    ]
