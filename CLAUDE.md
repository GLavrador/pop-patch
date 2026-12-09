# pop-patch

Steam patch notes versus player review sentiment over time. Roadmap and decisions: `docs/decisions.md`.

## Commands

uv runs as `python -m uv` on this Windows machine.

- Install: `python -m uv sync`
- Tests: `python -m uv run pytest`
- Lint and format: `python -m uv run ruff check --fix` and `python -m uv run ruff format`
- CLI: `python -m uv run pop-patch --help`
- Collect into bronze: `python -m uv run pop-patch collect all` (narrow with `--appid`, `--cohort`, `--start`; `--rate` defaults to 1 request per second). Long runs go in the background; they resume where they stopped.
- Collection progress: `python -m uv run pop-patch status`

## Code

- Almost no comments and no docstrings. Clear names and types instead; comment only a non-obvious why.
- Python 3.13, package in `src/pop_patch/`, tests in `tests/`.
- Every Steam call goes through the shared client in `src/pop_patch/steam/`, which owns pacing and retries.

## Data rules

- Never commit `data/`, `.env` or `*.duckdb`.
- Bronze is append-only Parquet in `data/bronze/<source>/ingest_date=YYYY-MM-DD/`. Never rewrite it; later layers deduplicate.
- Never store or log Steam author fields (`author.*`, including `steamid`). Reviews are kept as per-game daily counts.
- GetAppReviews always uses `languages=["all"]`, `purchase_type=1` and `filter_offtopic_activity=false`.
- Never imply affiliation with Valve or Steam.

## Git and pull requests

- Never commit to `main`. One branch per change: `feat/`, `fix/`, `chore/` or `docs/` plus a short slug.
- Commit messages and PR titles follow Conventional Commits, for example `feat: add news collector`.
- The agent opens its own PR with `gh pr create`, enables auto-merge with `gh pr merge --auto --squash`, and pushes fixes until CI is green and the PR merges. Never bypass branch protection.
- PR description: one to three direct lines, no headings, no checklists.
- No attribution: never add `Co-Authored-By` trailers to commits or "Generated with Claude Code" to PRs.

## Language

Code, docs, commits and PRs in English. Talk to the user in Portuguese.
