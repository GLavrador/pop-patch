# Phase 1 spike: go

Decided on 2026-12-09 with the 10 games of cohort `spike` in [catalog/games.csv](../../catalog/games.csv), reading Steam from 2023-01-01 (or the first review) to 2026-12-08.

## Criteria

| Criterion | Target | Result | Met |
|---|---|---|---|
| Daily review series | From 2023-01-01 or the first review, for at least 9 of 10 games | 10 of 10, 12,363 game-days ([checks](review-checks.md)) | yes |
| Monthly totals | Within ±2% of the store review histogram | The daily series matches the API's own monthly totals (0.0% median gap, 0.1% at most). Against the store histogram the median gap is 3.0% to 6.9% per game, and only 30 of the 354 months of the nine paid games fall within ±2% | no, explained below |
| Rate without a key | At least 0.5 requests per second | 2 per second on both endpoints with no 429; about 12,000 calls then collected the series at 1.5 to 2 per second without a single 429 ([rate limits](rate-limits.md)) | yes |
| Announcement text | Full text in at least 80% of posts, patches identifiable | 92% of posts since 2023 have 200 characters or more; on 30 labeled posts, tag plus title rules reach 82% precision and 82% recall ([news quality](news-quality.md)) | yes |
| Known stories | At least 4 hypotheses visible as a clear change | 6 of 9 ([events](events.md)) | yes |

## Why the missed criterion does not block

The criterion assumed the store histogram counts the same reviews as the API. It does not:

- For paid games the histogram counts Steam purchases only. Over the last 7 days, Steam purchases were 63% of all Helldivers 2 reviews (956 of 1,516).
- Against a monthly API call restricted to Steam purchases, the Helldivers 2 gap falls from 41% to 3.4%, and the nine paid games sit between 3.0% and 6.9%. The histogram is almost always the higher number, and the gap grows with the age of the month (Helldivers 2: 1.7% for November 2026, 4.6% for March 2024, 11% for May 2024), which fits reviews deleted later that the histogram still counts.
- Counter-Strike 2 is free to play and its histogram counts every review: against all purchases it sits 1.8% above for November 2026 and 7.2% above for November 2025, the same pattern.
- The daily series is internally exact: summing the days gives the API's own total for the month.

The project keeps every purchase type, since players who own a key or a gift review the game too, and treats the histogram as a sanity check only.

## What the spike changed

- The `patchnotes` tag finds only 64% of patches, so the AI classification of Phase 4 is needed; tag plus title rules are the baseline it has to beat.
- Two hypotheses were wrong, which is the point of testing them. Escalation of Freedom (Helldivers 2) came with a 31-point drop, and the recovery came a month later with patch 1.001.100 (+16 points, an exploratory event). Cyberpunk 2077 was already at 93% before update 2.0, so 2.0 moved volume (5.7x) but not the share.
- Review bombs are short. The Helldivers 2 PSN wave lasted about three days, so a 14-day window shows only -8 points while volume jumped 16.6x. Phase 5 needs several windows and a volume spike signal.
- Valve's off-topic filter changed nothing for that wave, so bombing has to be detected from the data.
- Heated reviews get edited: 77 of 100 Helldivers 2 reviews written on 2024-05-04 were edited on a later day. Counts carry the current verdict, a limitation Phase 5 documents.
- Counts drift slightly between reads (Helldivers 2 on 2024-05-04: 88,592, then 88,591 a few hours later), so each run re-reads the last days.
- The store histogram gives the first review day, which saves calls before release.
- None of the 415 game-months in the spike has 100 reviews or fewer, so the pagination shortcut planned for small months is dropped unless smaller games join the catalog.
- Deep Rock Galactic, the control, stays between 92% and 99.6% positive in every one of 205 weeks, so the swings elsewhere are not noise from the method.
- Other drops show up outside the hypotheses (Counter-Strike 2 at launch in September 2023, Fallout 4 in November 2025, Helldivers 2 in May 2026): material for Phase 5.

![Overview](charts/overview.png)

## Next: Phase 2

Bronze ingestion for 150 games at 1 request per second: announcements, daily review counts and app metadata into append-only Parquet, with a run log and a manual Actions workflow that checks Steam accepts GitHub's runners.
