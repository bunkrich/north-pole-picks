# Build note: licensed ratings sources (Dec 6, 2026)

## Why
OMDb's terms are personal/non-commercial with no index or derivative works without written permission,
and IMDb asks that its data come only from its own datasets. So OMDb is gone.

## What changed
- **IMDb** rating + votes: only from IMDb's non-commercial dataset `title.ratings.tsv.gz`
  (downloaded once per run). Credit line in the footer and README:
  "Information courtesy of IMDb (https://www.imdb.com). Used with permission."
- **Rotten Tomatoes + Metacritic**: only from Wikidata (CC0).
- **Directors**: from TMDB credits (they used to come from OMDb).
- **Allow-list**: every rating carries a `via` tag; `catalog.LICENSED_RATINGS` lists the allowed sources, and
  anything else (old OMDb values) is dropped before scoring and never carried forward.
- **Critics sub-score** on movie pages: shown only when both RT and Metacritic have scored the movie.
  It still counts toward the Picks Score either way.
- OMDb removed from the pipeline, the workflow's secrets, README and CLAUDE.md. The workflow now keeps each
  run's fetched data as a 7-day artifact, so a run the tests reject can still be inspected.

## Run log (Refresh data workflow on this branch)
| Run | Fetch | Validation | Notes |
|---|---|---|---|
| 47649945993 | ok: 3,226 movies, IMDb dataset matched 2,886, Wikidata 518 critics scores for 349 movies, 2,861 old OMDb values dropped, 4,230 TMDB requests | failed: benchmark (Rudolph 1964 at #28, limit #20) | nothing published |
| 47651219131 | ok (same counts) | failed: same benchmark | added the inspection artifact |
| 47652124042 | ok (same counts) | failed: same benchmark | temporary log dump used to build the preview data, then removed |

The preview's `data/movies.json` is main's dataset with these fetched ratings and directors, rescored.
Streaming data in it is main's; the next real refresh replaces it.

## Score impact (main list, 2,587 movies)
| | This PR (IMDb dataset + Wikidata) | Option B (no IMDb at all) |
|---|---|---|
| Picks Score changed | 598 movies | 1,209 movies |
| Average change | 0.4 points | 2.5 points |
| Changed by 1–2 | 533 | 468 |
| Changed by 3–5 | 45 | 264 |
| Changed by 6–10 | 15 | 342 |
| Changed by 11+ | 5 (new 2026 TV movies gaining IMDb votes OMDb never had) | 135 (Rudolph −23, Charlie Brown −22) |
| Top 15 | same movies, Muppet Christmas Carol in for A Charlie Brown Christmas | every score drops ~10–16 points |

Coverage: IMDb ratings 2,583 → 2,882; RT 350 → 345; Metacritic 272 → 173 (OMDb had more Metacritic);
directors 2,895 → 3,117.

## Open (Brent's call)
1. **IMDb's dataset terms**: IMDb's help page says its datasets are for "personal and non-commercial use"
   and must not be "altered/republished/resold/repurposed to create any kind of online/offline database
   of movie information", except for individual personal use. A public site's score built from it doesn't
   clearly fit, even with the credit line. Options: keep it (as this PR does), drop IMDb (option B, one line:
   remove `"imdb"` from `catalog.LICENSED_RATINGS` and the credit line), or ask IMDb for a license.
2. **Benchmark**: Wikidata has no Tomatometer for Rudolph (1964) or A Charlie Brown Christmas (1965), so both
   became audience-only. Rudolph falls to #28 and the benchmark (top 20) fails, so the daily refresh would be
   rejected until this is settled.
3. Delete the `OMDB_API_KEY` GitHub secret after merge.

## Update, Dec 6 afternoon: IMDb off until IMDb says yes (Brent's decision)
Brent chose to drop IMDb for now and ask IMDb for permission. `"imdb"` is out of `catalog.LICENSED_RATINGS`
(kept as `catalog.IMDB_LICENSED`), so the refresh skips IMDb's download, saved IMDb values are dropped, and
the IMDb credit line and the IMDb wording on the About page and movie pages switch off. Adding
`IMDB_LICENSED` back turns all of it on again. Tests cover both states.

Score impact against the live site (main list, 2,529 movies with a score in both):
- 1,209 changed, 1,271 unchanged, mean |Δ| 2.46, median 0
- |Δ| 1–2: 468 · 3–5: 264 · 6–10: 342 · 11+: 135
- Biggest drops: Merry Christmas (2024) −27, Blackadder's Christmas Carol −24, Rudolph (1964) −23,
  A Charlie Brown Christmas −22. Older and TV titles fall most: TMDB has far fewer voters than IMDb
  (about 1/40 on movies with both), and Wikidata lacks critics scores for many of them.

Benchmark without IMDb: 2 of 4 checks fail.
- Classics top 20: A Charlie Brown Christmas #38, Rudolph #50 (everything else passes; Muppet Christmas Carol #20).
- Duds sink: Home Alone 4 is #126 of the 150 best-known (needs > 130). TMDB rates it 4.5/10 where IMDb had 2.6.

What I tried, without loosening the benchmark:
- TMDB vote factor 8 → 25/37/50 (37 is the measured median IMDb/TMDB ratio): Charlie Brown #32 at best, Rudolph #43.
- A grid of TMDB stretch (1–2.5×), TMDB prior (150/500/1000) and part weights: no setting passes;
  the best still leaves Rudolph at #27–34, and stretching far enough to lift it starts pushing crowd favorites out.
- Adding a Rotten Tomatoes score of 95 to both (hypothetical, not committed): Charlie Brown #17, Rudolph #23,
  Home Alone 4 still #126.
So TMDB + Wikidata alone don't carry enough signal for older TV specials, and retuning to force a pass would
be overfitting. This needs Brent's call (see the PR).

Note: the Refresh data and TV airings workflows run the full test suite, so while the benchmark fails on
`main` they reject every new data commit.
