# News quality

Official announcements only (`steam_community_announcements`), full history of the 10 spike games, fetched on 2026-12-09. Text is measured after stripping BBCode, HTML and image or video embeds. The heuristic marks a patch when the post has the `patchnotes` tag or its title mentions a patch, hotfix, update, fixes or a version number.

## Per game

| Game | Announcements | Oldest | Since 2023 | `patchnotes` tag | Heuristic patch | Median text | Under 200 chars |
|---|---|---|---|---|---|---|---|
| Counter-Strike 2 | 463 | 2012-08-14 | 322 | 79% | 79% | 635 | 11% |
| Hunt: Showdown 1896 | 1496 | 2017-12-12 | 579 | 5% | 19% | 347 | 13% |
| Deep Rock Galactic | 506 | 2016-12-15 | 177 | 27% | 31% | 1384 | 3% |
| Path of Exile 2 | 266 | 2024-06-10 | 266 | 2% | 14% | 679 | 8% |
| Warhammer 40,000: Space Marine 2 | 144 | 2022-12-09 | 143 | 6% | 60% | 2246 | 3% |
| Stardew Valley | 75 | 2016-01-29 | 28 | 46% | 68% | 931 | 0% |
| Cities: Skylines II | 197 | 2023-06-11 | 197 | 4% | 27% | 4530 | 4% |
| Cyberpunk 2077 | 123 | 2019-06-09 | 55 | 9% | 47% | 734 | 2% |
| Helldivers 2 | 174 | 2023-09-22 | 174 | 41% | 63% | 2789 | 3% |
| Fallout 4 | 90 | 2015-09-22 | 20 | 15% | 50% | 1396 | 10% |

## Since 2023, all games

- 1961 announcements since 2023-01-01.
- Markup: 98% use BBCode, 0% use HTML.
- Text after cleaning: 8% under 200 characters, 0% empty, median 894 characters.
- `patchnotes` tag versus title rules: both 439, tag only 6, title only 314, neither 1202.

## Manual check of 30 random announcements since 2023

Read by the agent from the title and opening text; labels live in `spikes/news_sample_labels.csv`. A patch is a post that ships or documents a change to the game; previews, dev blogs, streams, events and giveaways are not.

11 of 30 sampled announcements are patches.
- `patchnotes` tag: precision 100%, recall 64% (7 hits, 0 false alarms, 4 misses).
- Heuristic: precision 82%, recall 82% (9 hits, 2 false alarms, 2 misses).

| Game | Date | Title | Tag | Heuristic | Patch (manual) |
|---|---|---|---|---|---|
| Counter-Strike 2 | 2023-06-15 | Release Notes for 6/15/23 | yes | yes | yes |
| Cities: Skylines II | 2023-06-29 | Managing Traffic | no | no | no |
| Hunt: Showdown 1896 | 2023-08-09 | We're Live - Tide of Shadows Gameplay Stream #4 | no | no | no |
| Deep Rock Galactic | 2023-10-25 | What’s coming in the November Maintenance Update | no | yes | no |
| Hunt: Showdown 1896 | 2023-10-26 | We're Live - Halloween Twitch Drops Gameplay Live Stream #1 | no | no | no |
| Hunt: Showdown 1896 | 2024-03-07 | We're Live - First Desolation's Wake Gameplay Stream | no | no | no |
| Hunt: Showdown 1896 | 2024-05-06 | We're Live! - Last Desolation's Wake Gameplay Stream | no | no | no |
| Counter-Strike 2 | 2024-06-26 | Release Notes for 06/26/2024 | yes | yes | yes |
| Path of Exile 2 | 2024-08-23 | Boss Design in Path of Exile 2 | no | no | no |
| Deep Rock Galactic | 2024-10-08 | We’re joining some other devs for a big broadcast today! | no | no | no |
| Cyberpunk 2077 | 2024-10-10 | Blocktober 2 - Marta Dobińska | no | no | no |
| Cyberpunk 2077 | 2024-10-16 | Blocktober 3 — Andrzej Giełzak | no | no | no |
| Counter-Strike 2 | 2024-10-29 | Release Notes for 10/28/2024 | yes | yes | yes |
| Counter-Strike 2 | 2025-01-25 | Seasons Change | no | no | no |
| Helldivers 2 | 2025-02-04 | Super Earth calls for devotees with the latest Warbond: Servants of F… | no | no | no |
| Cities: Skylines II | 2025-02-13 | China Pack | no | no | no |
| Hunt: Showdown 1896 | 2025-07-03 | Developer Insight - Returning Items to the Bayou & Beyond | no | no | no |
| Path of Exile 2 | 2025-07-11 | Patch 0.2.1b Live Now | no | yes | yes |
| Helldivers 2 | 2025-07-15 | PATCH 01.003.200 | no | yes | yes |
| Warhammer 40,000: Space Marine 2 | 2026-01-29 | January Community Update | no | yes | no |
| Counter-Strike 2 | 2026-02-04 | Counter-Strike 2 Update | yes | yes | yes |
| Counter-Strike 2 | 2026-02-25 | Counter-Strike 2 Update | yes | yes | yes |
| Counter-Strike 2 | 2026-03-04 | Counter-Strike 2 Update | yes | yes | yes |
| Fallout 4 | 2026-05-27 | Fallout 4 Update - May 27th | yes | yes | yes |
| Warhammer 40,000: Space Marine 2 | 2026-07-28 | Arch Enemies - Community Event | no | no | no |
| Helldivers 2 | 2026-08-06 | HELLDIVERS 2 Is Raising the Level Cap to 300 | no | no | yes |
| Cities: Skylines II | 2026-08-20 | City Corner #11 - Autumn Breeze | no | no | no |
| Hunt: Showdown 1896 | 2026-08-24 | New Player Guide \| Hunt: Showdown 1896 | no | no | no |
| Path of Exile 2 | 2026-08-27 | Watch GGG Live and Final ExileCon Qualifier - New Twitch Drops | no | no | no |
| Counter-Strike 2 | 2026-09-22 | Rush Hour | no | no | yes |
