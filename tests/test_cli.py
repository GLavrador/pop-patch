from datetime import UTC, date, datetime, timedelta
from importlib.metadata import version

from typer.testing import CliRunner

from pop_patch.bronze import ParquetBronze
from pop_patch.cli import app

STAMP = {"run_id": "run", "fetched_at": datetime(2024, 1, 2, tzinfo=UTC)}


def test_version_prints_package_version():
    result = CliRunner().invoke(app, ["version"])

    assert result.exit_code == 0
    assert result.stdout.strip() == version("pop-patch")


def test_status_reports_review_progress(tmp_path):
    catalog = tmp_path / "games.csv"
    catalog.write_text("appid,name,cohort,hypothesis\n10,Game,main,\n", encoding="utf-8")
    yesterday = date.today() - timedelta(days=1)
    store = ParquetBronze(tmp_path / "bronze")
    store.append("apps", [{"appid": 10, "first_review_day": yesterday - timedelta(days=3)} | STAMP])
    store.append(
        "review_days",
        [
            {"appid": 10, "day": yesterday - timedelta(days=offset), "total": 1} | STAMP
            for offset in range(2)
        ],
    )

    result = CliRunner().invoke(
        app, ["status", "--data-dir", str(tmp_path), "--catalog", str(catalog)]
    )

    assert result.exit_code == 0
    assert "metadata for 1" in result.stdout
    assert "review days: 2 of 4 (50.0%)" in result.stdout
