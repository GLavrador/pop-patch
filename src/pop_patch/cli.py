from datetime import datetime
from enum import StrEnum
from importlib.metadata import version as package_version
from pathlib import Path
from typing import Annotated

import typer

from pop_patch.bronze import ParquetBronze
from pop_patch.catalog import load_catalog
from pop_patch.collect import (
    Run,
    collect_apps,
    collect_news,
    collect_reviews,
    finish_run,
    review_progress,
)
from pop_patch.llm_cli import llm_app
from pop_patch.steam.http import SteamClient

app = typer.Typer(help="pop-patch command line.", no_args_is_help=True)
app.add_typer(llm_app, name="llm")


class Target(StrEnum):
    ALL = "all"
    APPS = "apps"
    NEWS = "news"
    REVIEWS = "reviews"


@app.callback()
def main() -> None:
    pass


@app.command()
def version() -> None:
    typer.echo(package_version("pop-patch"))


@app.command()
def collect(
    target: Annotated[Target, typer.Argument()] = Target.ALL,
    data_dir: Annotated[Path, typer.Option(envvar="POP_PATCH_DATA_DIR")] = Path("data"),
    catalog: Annotated[Path, typer.Option()] = Path("catalog/games.csv"),
    appid: Annotated[list[int] | None, typer.Option(help="Only these app ids.")] = None,
    cohort: Annotated[str | None, typer.Option(help="Only this catalog cohort.")] = None,
    rate: Annotated[float, typer.Option(help="Requests per second.")] = 1.0,
    start: Annotated[datetime, typer.Option(formats=["%Y-%m-%d"])] = datetime(2023, 1, 1),
) -> None:
    appids = appid or [
        game.appid for game in load_catalog(catalog) if cohort is None or game.cohort == cohort
    ]
    store = ParquetBronze(data_dir / "bronze")
    run = Run(command=f"collect {target}")
    with SteamClient(rate_per_second=rate) as client:
        if target in (Target.ALL, Target.APPS):
            collect_apps(client, store, appids, run, typer.echo)
        if target in (Target.ALL, Target.NEWS):
            collect_news(client, store, appids, run, typer.echo)
        if target in (Target.ALL, Target.REVIEWS):
            collect_reviews(client, store, appids, run, start=start.date(), progress=typer.echo)
        finish_run(store, run, client, len(appids))
    typer.echo(
        f"run {run.run_id}: {len(appids)} games, {client.calls} calls, "
        f"{client.throttled} throttled, rows {dict(run.rows)}, {len(run.errors)} errors"
    )
    for error in run.errors:
        typer.echo(error, err=True)
    if run.errors:
        raise typer.Exit(1)


@app.command()
def status(
    data_dir: Annotated[Path, typer.Option(envvar="POP_PATCH_DATA_DIR")] = Path("data"),
    catalog: Annotated[Path, typer.Option()] = Path("catalog/games.csv"),
) -> None:
    store = ParquetBronze(data_dir / "bronze")
    appids = [game.appid for game in load_catalog(catalog)]
    with store.connect() as db:
        apps = db.execute("SELECT count(DISTINCT appid) FROM apps").fetchone()[0]
        posts, posted = db.execute("SELECT count(*), count(DISTINCT appid) FROM news").fetchone()
        last = db.execute(
            "SELECT command, strftime(finished_at AT TIME ZONE 'UTC', '%Y-%m-%d %H:%M'), calls, "
            "throttled, len(errors) FROM runs ORDER BY finished_at DESC LIMIT 1"
        ).fetchone()
    done, expected = review_progress(store, appids)
    typer.echo(f"catalog: {len(appids)} games, metadata for {apps}")
    typer.echo(f"news: {posts:,} announcements from {posted} games")
    share = f"{done / expected:.1%}" if expected else "-"
    typer.echo(f"review days: {done:,} of {expected:,} ({share})")
    if last:
        command, finished, calls, throttled, errors = last
        typer.echo(
            f"last finished run: {command} at {finished} UTC, {calls:,} calls, "
            f"{throttled} throttled, {errors} errors"
        )
