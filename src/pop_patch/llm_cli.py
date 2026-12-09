from datetime import UTC, datetime
from enum import StrEnum
from pathlib import Path
from typing import Annotated

import anthropic
import duckdb
import typer

from pop_patch.annotations import AnnouncementLabel, Category
from pop_patch.announcements import evaluation_announcements, stored_announcements
from pop_patch.batches import BudgetExceededError, label_announcements, pending
from pop_patch.bronze import ParquetBronze
from pop_patch.classify import MODELS, PROMPT_VERSION, Announcement, estimate_cost, usage_cost
from pop_patch.collect import Run
from pop_patch.evaluation import label_scores, patch_scores
from pop_patch.labeling import parse_label, read_label_rows

llm_app = typer.Typer(help="Label announcements with Claude.", no_args_is_help=True)

SAMPLE = Path("eval/sample.csv")
LABELS = Path("eval/labels.csv")
CATALOG = Path("catalog/games.csv")


class ModelName(StrEnum):
    HAIKU = "haiku"
    SONNET = "sonnet"
    OPUS = "opus"


class Scope(StrEnum):
    EVAL = "eval"
    ALL = "all"


DataDir = Annotated[Path, typer.Option(envvar="POP_PATCH_DATA_DIR")]
Since = Annotated[datetime, typer.Option(formats=["%Y-%m-%d"])]


def announcements_for(scope: Scope, data_dir: Path, since: datetime) -> list[Announcement]:
    if scope is Scope.EVAL:
        return evaluation_announcements(SAMPLE, data_dir / "labels" / "texts.parquet")
    return stored_announcements(ParquetBronze(data_dir / "bronze"), CATALOG, since.date())


@llm_app.command()
def estimate(
    model: ModelName = ModelName.HAIKU,
    scope: Scope = Scope.EVAL,
    data_dir: DataDir = Path("data"),
    since: Since = datetime(2023, 1, 1),
) -> None:
    spec = MODELS[model]
    items = announcements_for(scope, data_dir, since)
    todo = pending(ParquetBronze(data_dir / "bronze"), spec, items)
    typer.echo(
        f"{spec.model_id}: {len(todo)} of {len(items)} posts to label, "
        f"about US$ {estimate_cost(spec, todo):.2f} with the Batch API"
    )


@llm_app.command("run")
def run_batch(
    budget_usd: Annotated[float, typer.Option(help="Stop before submitting above this estimate.")],
    model: ModelName = ModelName.HAIKU,
    scope: Scope = Scope.EVAL,
    data_dir: DataDir = Path("data"),
    since: Since = datetime(2023, 1, 1),
) -> None:
    spec = MODELS[model]
    run = Run(command=f"llm run {model} {scope}")
    try:
        cost = label_announcements(
            anthropic.Anthropic(),
            ParquetBronze(data_dir / "bronze"),
            spec,
            announcements_for(scope, data_dir, since),
            budget_usd,
            run,
            progress=typer.echo,
        )
    except BudgetExceededError as error:
        typer.echo(str(error), err=True)
        raise typer.Exit(1) from error
    typer.echo(f"labeled {run.rows['llm_labels']} posts for about US$ {cost:.4f}")


def share(value: float | None) -> str:
    return "-" if value is None else f"{value:.0%}"


@llm_app.command()
def report(data_dir: DataDir = Path("data"), output: Path = Path("eval/results.md")) -> None:
    gold = {gid: parse_label(row) for gid, row in read_label_rows(LABELS).items()}
    if not gold:
        typer.echo("No labels yet: label posts on the labeling page first.", err=True)
        raise typer.Exit(1)
    gold_patch = {gid: label.category is Category.PATCH for gid, label in gold.items()}
    rows = []
    rules_file = data_dir / "gold" / "fct_announcements.parquet"
    if rules_file.exists():
        rules = dict(
            duckdb.execute(
                f"SELECT gid, is_patch FROM read_parquet('{rules_file.as_posix()}')"
            ).fetchall()
        )
        scores = patch_scores(gold_patch, {gid: rules.get(gid) for gid in gold})
        rows.append(
            ["Rules: tag or title", scores.answered, share(scores.precision), share(scores.recall)]
            + [share(scores.f1), "-", "-", "-", "-", "0", "0"]
        )
    with ParquetBronze(data_dir / "bronze").connect() as db:
        stored = db.execute(
            "SELECT gid, model, category, size, change_types, balance_direction, "
            "input_tokens, output_tokens FROM llm_labels WHERE prompt_version = ? "
            "QUALIFY row_number() OVER (PARTITION BY gid, model ORDER BY fetched_at DESC) = 1",
            [PROMPT_VERSION],
        ).fetchall()
    for spec in MODELS.values():
        mine = [row for row in stored if row[1] == spec.model_id and row[0] in gold]
        if not mine:
            continue
        predicted = {
            gid: AnnouncementLabel(
                category=category,
                size=size,
                change_types=change_types or [],
                balance_direction=direction,
            )
            if category
            else None
            for gid, _, category, size, change_types, direction, _, _ in mine
        }
        patch = patch_scores(
            gold_patch,
            {
                gid: None if label is None else label.category is Category.PATCH
                for gid, label in predicted.items()
            },
        )
        labels = label_scores(gold, predicted)
        cost = usage_cost(spec, sum(row[6] for row in mine), sum(row[7] for row in mine))
        rows.append(
            [
                spec.model_id,
                patch.answered,
                share(patch.precision),
                share(patch.recall),
                share(patch.f1),
                share(labels.category_accuracy),
                share(labels.size_accuracy),
                share(labels.change_type_f1),
                share(labels.direction_accuracy),
                f"{cost:.3f}",
                f"{cost / len(mine) * 1000:.2f}",
            ]
        )
    headers = [
        "Labeler",
        "Answered",
        "Patch precision",
        "Patch recall",
        "Patch F1",
        "Category accuracy",
        "Size accuracy",
        "Change types F1",
        "Balance direction accuracy",
        "Cost (US$)",
        "Per 1,000 posts (US$)",
    ]
    lines = [
        "# Evaluation results",
        "",
        f"Prompt {PROMPT_VERSION}, scored on {datetime.now(UTC):%Y-%m-%d} against {len(gold)} "
        "labeled posts (`eval/labels.csv`). Patch scores treat the task as patch or not; size, "
        "change types and balance direction count only posts that both the label and the answer "
        "call patches. Costs use Batch API prices.",
        "",
        "| " + " | ".join(headers) + " |",
        "|" + "---|" * len(headers),
        *["| " + " | ".join(str(cell) for cell in row) + " |" for row in rows],
        "",
    ]
    output.write_text("\n".join(lines), encoding="utf-8", newline="\n")
    typer.echo("\n".join(lines))
