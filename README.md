# pop-patch

Which update saved a game, and which one sank it? pop-patch lines up the patch notes of Steam games with how players review them over time.

> Status: Phase 3, dbt models, while the bronze backfill of the [125-game catalog](docs/catalog.md) runs. The Phase 1 spike ended in a go ([verdict](docs/spike/README.md)); the roadmap and the decisions behind it are in [docs/decisions.md](docs/decisions.md).

## Questions

- Which updates moved player reception the most, up or down?
- Which kinds of change do players welcome or reject: balance, content, fixes, performance, monetization?
- Can the content of a patch predict how it will be received?

## How it works

| Layer | What | Tools |
|---|---|---|
| Ingestion | Official announcements and per-game daily review counts | Python, httpx, Steam Web API |
| Storage | Append-only raw files and an analytical warehouse | Parquet, DuckDB |
| Modeling | Bronze, silver and gold layers with data tests | dbt (dbt-duckdb) |
| Applied AI | Patch classification and structured change extraction, scored against hand labels | Claude API |
| Analysis | Event study around each patch | pandas, statsmodels |
| Product | Dashboard and AI search over patch notes | Streamlit |

## Quickstart

Requires Python 3.13 and [uv](https://docs.astral.sh/uv/).

```bash
uv sync
uv run pytest
uv run pop-patch collect all --appid 548430 --start 2026-11-01
mkdir -p data/gold
uv run dbt build --project-dir dbt --profiles-dir dbt
```

## Data

- Patch notes come from `ISteamNews/GetNewsForApp`, official announcements feed only.
- Reviews come from `IUserReviewsService/GetAppReviews` and are kept only as per-game daily counts of positive and negative reviews. No reviewer identifiers are stored.

Data is collected at a low request rate and is not redistributed.

## Disclaimer

pop-patch is an independent project. It is not affiliated with, endorsed by or sponsored by Valve Corporation or Steam. It uses the Steam Web API.

## License

[MIT](LICENSE)
