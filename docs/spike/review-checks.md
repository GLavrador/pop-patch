# Daily review counts: checks

Series: one `GetAppReviews` call per game-day, from 2023-01-01 or the first review to 2026-12-08, all languages, all purchase types, review bombs included. Checked on 2026-12-09.

## Coverage

| Game | First day | Days |
|---|---|---|
| Counter-Strike 2 | 2023-01-01 | 1438 |
| Fallout 4 | 2023-01-01 | 1438 |
| Stardew Valley | 2023-01-01 | 1438 |
| Deep Rock Galactic | 2023-01-01 | 1438 |
| Helldivers 2 | 2024-02-08 | 1035 |
| Hunt: Showdown 1896 | 2023-01-01 | 1438 |
| Cities: Skylines II | 2023-10-24 | 1142 |
| Cyberpunk 2077 | 2023-01-01 | 1438 |
| Warhammer 40,000: Space Marine 2 | 2024-09-05 | 825 |
| Path of Exile 2 | 2024-12-06 | 733 |

## Monthly totals

Complete months only. Internal: the sum of the daily series against one `GetAppReviews` call for the whole month, all purchases. Store: the same monthly call restricted to Steam purchases against the store review histogram, which counts Steam purchases only (see the purchase type check below). Within ±2% is the go criterion.

| Game | Months | Internal median gap | Internal largest gap | Internal within ±2% | Store months | Store median gap | Store largest gap | Store within ±2% |
|---|---|---|---|---|---|---|---|---|
| Helldivers 2 | 33 | 0.0% | 0.0% | 100.0% | 33 | 3.4% | 11.0% | 15.2% |
| Cyberpunk 2077 | 47 | 0.0% | 0.0% | 100.0% | 47 | 4.7% | 8.3% | 4.3% |
| Path of Exile 2 | 23 | 0.0% | 0.0% | 100.0% | 23 | 3.9% | 6.9% | 4.3% |
| Fallout 4 | 47 | 0.0% | 0.0% | 100.0% | 47 | 4.8% | 8.8% | 8.5% |
| Stardew Valley | 47 | 0.0% | 0.0% | 100.0% | 47 | 4.2% | 8.2% | 8.5% |
| Warhammer 40,000: Space Marine 2 | 26 | 0.0% | 0.0% | 100.0% | 26 | 3.0% | 5.3% | 19.2% |
| Hunt: Showdown 1896 | 47 | 0.0% | 0.0% | 100.0% | 47 | 6.9% | 10.2% | 0.0% |
| Cities: Skylines II | 37 | 0.0% | 0.1% | 100.0% | 37 | 3.4% | 5.9% | 13.5% |
| Counter-Strike 2 | 47 | 0.0% | 0.0% | 100.0% | 47 | 49.4% | 68.5% | 0.0% |
| Deep Rock Galactic | 47 | 0.0% | 0.0% | 100.0% | 47 | 4.6% | 6.8% | 8.5% |

## Purchase type: all (stored) versus Steam purchases only, last 7 days

| Game | All: total | Steam only: total | All: negative | Steam only: negative |
|---|---|---|---|---|
| Counter-Strike 2 | 8627 | 8083 | 1760 | 1582 |
| Helldivers 2 | 1516 | 956 | 859 | 512 |

## Review bombs: included (stored) versus Valve's off-topic filter

Helldivers 2, 2024-05-01 to 2024-05-10.

| Included: total | Filtered: total | Included: negative | Filtered: negative |
|---|---|---|---|
| 398190 | 398189 | 132912 | 132914 |

## Which date the filter uses

Up to 100 reviews from one day, read only for their timestamps.

| Game | Day | Reviews read | Created that day | Edited on another day |
|---|---|---|---|---|
| Helldivers 2 | 2024-05-04 | 100 | 100 | 77 |
| Counter-Strike 2 | 2026-12-01 | 100 | 100 | 0 |
| Stardew Valley | 2024-03-20 | 100 | 100 | 6 |

## Monthly volume

- 415 game-months; 0.0% have at most 100 reviews.
- Reading those months with one paginated call instead of one call per day saves 0 of 12363 calls (0.0%).
- 0.0% of game-days have no review at all.
