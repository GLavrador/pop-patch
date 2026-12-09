# Evaluation set

The reference labels the Phase 4 models are scored against.

- `sample.csv`: 150 announcements posted since 2023-01-01, drawn by `scripts/sample_for_labels.py`. Half are posts the rule baseline calls patches (the `patchnotes` tag or a patch-like title) and half are not, with at most two posts per game in each half, so the set spans 87 games and does not favor the rules. The draw is seeded and refuses to run twice.
- `labels.csv`: one row per labeled post, written by the labeling page. The project owner labels blind: the page never shows the rule baseline or a model answer.

The categories, sizes, change types and balance directions, with their definitions, live in `src/pop_patch/annotations.py`, which the models will use too.

Run the labeling page from the repo root:

```bash
uv run --group app streamlit run app/labeling.py
```

The post texts come from local bronze data (`data/labels/texts.parquet`, written with the sample) and are not committed.
