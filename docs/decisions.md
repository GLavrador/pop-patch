# Decisions

Taken before Phase 0, after live checks of the Steam and GitHub APIs on 2026-12-09.

## Data sources

| Topic | Decision | Why |
|---|---|---|
| Reviews endpoint | `IUserReviewsService/GetAppReviews/v1`, anonymous, parameters in `input_json` | `store.steampowered.com/appreviews` was switched off on 2026-10-22 and now redirects to the store home page |
| Review series | Per-game daily counts read from `query_summary` with `date_range_start` and `date_range_end`: one call per game-day | Cost does not depend on review volume (Helldivers 2 received 88,592 reviews on 2024-05-04), and no user data is stored |
| Review text | Only small samples near patches, from Phase 4 on, with `author.*` dropped at parse time | The Steam Web API terms allow retrieving data about a user only when that user asks |
| Review parameters | Always `languages=["all"]`, `purchase_type=1`, `filter_offtopic_activity=false` | The defaults return English only, Steam purchases only, and hide review bombs |
| Patch notes | `ISteamNews/GetNewsForApp/v2` with `feeds=steam_community_announcements`, paged backwards with `enddate` | Works without a key; history reaches the first announcements |
| Patch detection baseline | `patchnotes` tag plus title rules; AI classification in Phase 4 | The tag misses large updates (Helldivers 2 "Wings of Annihilation: 8.0.0" has none) |
| Undocumented store endpoints | `api/appdetails` and `appreviewhistogram` only for metadata and cross-checks | They can disappear the way `appreviews` did |
| Steam key | None | Both APIs work anonymously; the key that raises the limit exists only for the studio that owns the game |
| Request rate | 1 request per second by default (at most 86,400 calls a day), backoff on HTTP 429 with `Retry-After`, resumable runs | The anonymous limit is not published and the terms cap usage at 100,000 calls per day; the spike saw no throttling up to 2 requests per second on either endpoint ([rate limits](spike/rate-limits.md)) |
| Window and catalog | From 2023-01-01 (or release) to yesterday in UTC days; 10 games in the spike, 125 in Phase 2 (the target was 150; see below) | A 150-game backfill is about 216,000 calls, two to five days of collection |
| Count drift | Each run re-reads the last 3 days | Deleted reviews disappear and edited reviews can flip their vote |

## Stack

| Topic | Decision | Why |
|---|---|---|
| Language and tooling | Python 3.13, uv, ruff, pytest | |
| Modeling | dbt-core 1.12 with dbt-duckdb 1.11 | Both support Python 3.13. dbt v2 is out (package `dbt` 2.0), but its built-in DuckDB adapter is still in beta and lacks dbt-duckdb features used here (see Phase 3) |
| Raw storage | Append-only Parquet under `data/bronze/<source>/ingest_date=YYYY-MM-DD/<run_id>.parquet` | Re-runs never duplicate: silver deduplicates and incremental state comes from bronze |
| Warehouse | DuckDB locally; the app reads Parquet exported by dbt | DuckDB allows a single writer and locks the file on Windows |
| Product | Streamlit | AI search needs a server; static site generators do not fit |
| Production | MotherDuck Lite and Streamlit Community Cloud, both free | No credit card needed; `duckdb` pinned to the newest version MotherDuck supports |
| Scheduling | Daily GitHub Actions workflow with a keepalive | Scheduled workflows are disabled after 60 days without repository activity |

## Applied AI

| Topic | Decision | Why |
|---|---|---|
| Budget | R$ 50 per month | |
| Bulk model | `claude-haiku-5-5` through the Batch API, thinking off, low effort | About US$ 5 for the first full run (22,000 announcements classified, 11,000 patches extracted) |
| Model comparison | Rules, Haiku 5.5, Sonnet 5.5 and Opus 5.5 on the 150 labeled items only | About US$ 3 |
| Labels | 150 stratified announcements labeled blind by the project owner | Keeps the reference independent of the models under test |
| Cost control | Token count before each run, abort above budget, each item processed once per prompt version | |
| Embeddings | Local model (fastembed), hybrid search in DuckDB | No cost |
| Public AI search | Global daily cap, per-session limit, answer cache, Console spend limit | A public app lets anyone spend the API budget |

## After the Phase 1 spike

| Topic | Decision | Why |
|---|---|---|
| Verdict | Go, with the per-day count design | Four of five criteria met; the missed one assumed the store histogram counts the same reviews as the API ([spike](spike/README.md)) |
| Validating the review series | Daily sums against the API's own monthly totals; the store histogram is a sanity check only | For paid games the histogram counts Steam purchases only, and it still counts reviews deleted later |
| Small-month shortcut | Dropped unless smaller games join the catalog | None of the 415 game-months in the spike had 100 reviews or fewer |
| Review bombing | Detected from the data: volume spikes, later edits and several windows | Valve's off-topic filter did not flag the Helldivers 2 PSN wave |
| Patch detection baseline | `patchnotes` tag plus title rules | 82% precision and 82% recall on 30 labeled posts; the tag alone misses 36% of patches |

## Phase 2: bronze ingestion

| Topic | Decision | Why |
|---|---|---|
| Sources | `apps` (refreshed weekly, with the first review day from the store histogram), `news` (incremental from the newest stored post with a 7-day overlap, new `gid`s only), `review_days` (missing days plus the last 3), `runs` (one row per run with calls, rows and errors) | A second run fetches only what is new or may have changed |
| Failures | A failing game is logged in the run and the others continue; the command exits with code 1 when any error happened | A long backfill should not stop for one game |
| Storage interface | Collectors write through a two-method store (`append`, `connect`) | Phase 7 can swap local Parquet for MotherDuck without touching them |
| Runner access | Manual `steam-smoke` workflow collects one game from a GitHub runner | Confirms early that Steam answers GitHub's IP ranges; the first run collected 47 calls with no error |
| Catalog size | 125 games instead of 150: every candidate that passes the rules, plus the spike games and three games requested by the project owner ([catalog](catalog.md)) | Keeping the rules (at least 12 announcements a year) matters more than the round number; the collector is incremental, so the catalog can grow later |
| First review day | The rules use the first review from the store histogram, not the store release date | The release date moves to the 1.0 launch when a game leaves early access (Valheim, Palworld, Enshrouded) |

## Phase 3: dbt models

| Topic | Decision | Why |
|---|---|---|
| dbt version | Stay on dbt-core 1.12 with dbt-duckdb 1.11 | The models read bronze Parquet through `external_location` and export gold with the `external` materialization; the v2 DuckDB adapter is beta and does not cover all of dbt-duckdb yet |
| Layers | Silver views keep the latest fetch per key; gold tables are written as Parquet to `data/gold/` for the app | Bronze stays append-only, and the app reads files instead of the DuckDB file dbt holds open |
| Time zone | The DuckDB session runs in UTC | Announcement timestamps must fall on the same UTC days as the review counts |
| Patch days | All patch announcements of a game on one UTC day form one patch day; the `patchnotes` tag or the title rules mark a patch until Phase 4 | Hotfixes posted on the same day would otherwise duplicate windows |
| Patch windows | For 7, 14 and 30 days: before is the N days before the patch day, after is the patch day and the N - 1 days that follow; a window is complete when every day has data; other patch days inside the window are counted | The spike numbers (Helldivers 2: +16.11 points for patch 1.001.100, -8.13 for the PSN post) come out the same |
| Tests | 28 data tests and 3 unit tests; CI builds everything on small bronze fixtures | `dbt build` passing is the Phase 3 done criterion |

## Phase 4: reference labels

| Topic | Decision | Why |
|---|---|---|
| Taxonomy | Category (patch, event or promotion, roadmap or dev blog, other); for patches a size, the change types present (balance, content, fix, performance, monetization, ui) and the balance direction (buffs, nerfs, mixed), defined once in `src/pop_patch/annotations.py` | The labeling page and the model prompts read the same definitions |
| Sample | 150 posts since 2023: 75 the rule baseline calls patches and 75 it does not, at most two per game in each half, seeded ([eval](../eval/README.md)) | A random draw would be dominated by a few prolific games and would flatter the baseline |
| Labeling | Blind, by the project owner, on a local Streamlit page; labels are committed, post texts are not | Keeps the reference independent of the models under test |
| API access | A Claude Console account with prepaid credits, separate from the claude.ai subscription | The subscription covers the Claude apps, not API calls from the pipeline |
| Model settings | Every model answers through the Batch API with a JSON schema and low effort; Haiku 5.5 runs without thinking, Sonnet 5.5 thinks only between tool calls (it gets none), Opus 5.5 keeps adaptive thinking, which it cannot turn off | Close to equal footing at the lowest cost |
| No server-side fallback | Comparison runs never fall back to another model; refusals are scored as errors | A silent fallback would mix models in one column |
| Input | The post title and its text without markup, cut at 20,000 characters, with the cut recorded per post | Bounds the cost of a few very long patch notes; the record shows how often it happens |
| Idempotence | Results go to bronze `llm_labels` keyed by post, model, prompt version and text hash; reruns only send what is missing or failed | No post is paid for twice |
| Cost guard | `pop-patch llm run` needs `--budget-usd` and refuses to submit above it; estimates before any call: about US$ 1.80 to score Haiku, Sonnet and Opus on the 150 posts, about US$ 2.90 for Haiku on all 26,633 posts since 2023 | Stays inside R$ 50 a month |

## Repository

| Topic | Decision |
|---|---|
| Language | English for code, docs, commits and pull requests |
| Merges | Squash only, auto-merge on, branches deleted after merge |
| `main` protection | Pull request required with no approvals, `ci` check required, applies to admins |
| License | MIT for the code; data is not redistributed |

## Roadmap

| Phase | Scope | Done when |
|---|---|---|
| 0 | Foundation: package, CI, rules, branch protection | CI is green on `main` with one test |
| 1 | Data spike on 10 games: client, rate probe, news quality, daily counts, charts | Go or no-go against the criteria in `docs/spike/README.md` |
| 2 | Bronze ingestion for 150 games, run log, Actions smoke test | One command updates the catalog and a second run duplicates nothing |
| 3 | dbt silver and gold models with tests | `dbt build` passes |
| 4 | AI classification and change extraction, evaluated against labels | Metrics and cost per patch are documented |
| 5 | Event study with 7, 14 and 30 day windows, bombing and promotion controls | Results hold across windows |
| 6 | Streamlit product: game timeline, patch pages, findings, AI search, methodology | |
| 7 | Daily automation, monitoring, deploy | |
| 8 | Patch reception classifier with temporal validation | |
