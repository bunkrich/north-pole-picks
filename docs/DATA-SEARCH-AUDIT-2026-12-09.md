# Data, filters and search audit: Dec 9, 2026

Brent asked for a deep, full audit of the logic, the movie database, the filters and search, with the goal of
being *the best place to find Christmas movies*. Everything below was measured on the committed
`data/movies.json` (3,549 records, 3,195 published: 3,119 main list + 76 Secretly Christmas) and the built
`dist/movies.json`, unless it says otherwise. Fixes that shipped are in PR #15.

## TLDR

- 🚨 **Reliability was the biggest problem.** The catalog was frozen from Dec 7 to Dec 9: three refreshes in a row were
  rejected by per-movie tests that expected old TMDB values. Since the Dec 8 repo move, **no scheduled run has fired**
  (every refresh was started by hand, and the TV-airings job hasn't run in the new repo). The old repo, now the
  archive, was **still committing TV airings** overnight.
- ✅ **Coverage and tags are strong.** 33 of 34 Hallmark 2026 originals and 9 of 11 Lifetime 2026 originals are in, with
  the right channel tag. The two missing Lifetime titles may not be on TMDB yet. All 235 best-of-list titles are present,
  and 19 consistency checks on the tags found only a handful of edge cases (2 non-English movies missing "Non-English").
- ⚠️ **The Picks Score says nothing about TV movies.** The 479 scored Hallmark movies share just **10 different scores**,
  and 307 of them are exactly 30. Lifetime and GAF look the same. Most TV movies have under 125 TMDB votes, so Crowd
  (40% of the score) is 0 and the rating is pulled almost all the way to the average.
- 🔎 **Search was title-substring only.** "hallmark", "netflix", "lifetime", "hanukkah", any actor's name, "harold and
  kumar", "4 christmases" and any typo all returned **0 results**. "ted" found Spirited. PR #15 fixes all of these.
- 📺 **29% of published movies have no where-to-watch at all** (930). The gaps are concentrated in animated specials
  (41%), pre-1975 classics (41%), non-English films (72%) and this season's TV premieres.

## 1. Pipeline reliability

| Finding | Evidence | Status |
|---|---|---|
| Refreshes rejected by stale per-movie tests | Dec 8 21:32, Dec 9 01:30 and 13:46 UTC runs all `failed: validation`. The causes were A Christmas Proposal (Lifetime fact removed on purpose) and Christmas in Maple Hills (GAF premiere dropped by TMDB). TMDB is right on Maple Hills: it came out on DVD (Nov 7, 2023) and Fox Nation, and isn't on GAF's 2023 originals list. | Fixed by #11 and #13 |
| No scheduled runs on the new repo | Actions API: 0 runs with `event=schedule` since the repo was created on Dec 8. The 09:17 UTC refresh and the 10:41 UTC airings run on Dec 9 never started. | **Open.** Usually fixed by pushing any edit to the workflow files (GitHub re-registers the cron), then checking the next morning. |
| Archive still running jobs | `bunkrich/northpolepicks` (renamed to the history archive) committed "data: TV airings" at 22:05 and 03:57 UTC after the move. | **Open.** Turn off Actions in the archive (Settings → Actions → Disable). Look for any scheduled task still pointing at the old name. |
| The design makes a refresh fragile | `tests/test_audit_fixes.py` checks ~150 movie-specific values in live TMDB data. During a refresh, any TMDB edit (often a correction) blocks the **whole** catalog, so new premieres stay off the site during the busiest week. | **Proposal (below).** |

**Proposal: drift warns, it doesn't block.** Mark the per-movie data checks with a `data_expectation` decorator. In
PR CI they stay hard failures, as today. In the Refresh workflow (`NPP_DATA_DRIFT_LOG` set), a failure is written to
the run log as `data_drift` and posted to Discord #alerts, and the refresh still publishes. Logic tests, the build and
the ranking benchmark stay blocking. The cost of a drift is then one possibly-wrong tag for a day, not a catalog
frozen for days. The next PR's CI still forces someone to settle it, by pinning the fact in `curation.json` or
updating the test.

## 2. Coverage

- **This season.** Hallmark 2026: 33 of 34 originals (Deseret's list). The missing one, *Eight Nights for Love*, is a
  Hanukkah film and out of scope. Lifetime 2026: 9 of 11 (TVLine's list). *A Very Merry Detour* (Dec 12) and
  *Letters From Christmas Past* (Dec 13) are not in the data yet; the title search should pick them up once TMDB
  lists them.
- **Best-of lists:** 235 of 235 titles in the catalog.
- **Duplicates:** no repeated IMDb ids or slugs. 19 pairs share a title within a year; 18 are different movies.
  One is a real duplicate: *Love on the Christmas List* (2026) appeared twice (TMDB 1770388 and a cast-less stub,
  1799527). **Fixed in #15** (excluded, logged).
- **Scope gaps to decide:** Hanukkah films (Hallmark's *Love, Lights, Hanukkah!*, *Eight Gifts of Hanukkah* and others)
  are excluded because they don't mention Christmas, yet the site has a "Hanukkah & interfaith" filter with 13 movies.
  Six Australian *Christmas with Delta* concerts, parades and similar specials are in the main list under
  "Concerts & specials".

## 3. Data completeness (published movies)

| Field | Missing | Note |
|---|---|---|
| Where to watch (any) | 930 (29%) | 41% of animated, 41% of classics, 295 of 412 non-English, 202 of 2025–26 releases |
| Certification | 1,923 (60%) | most TV movies. Kids and Family rely on other signals for these (323 "kids" movies have no rating) |
| Trailer | 1,300 (41%) | |
| IMDb id | 245 (8%) | |
| Poster | 74 (2%) | placeholder art |
| Cast | 100% | not stored before #15 (TMDB already sent it) |
| Critics score | 2,896 (91%) | only 299 have RT or Metacritic via Wikidata |

**Network names.** TMDB's free-text release note was shown as-is in "premiered on …". 25 published movies showed notes
like "Source: Facebook", "PBS (duration: 55:10)" or "Philadelphia, Pennsylvania broadcast reg", and the same network
appeared under several spellings (ION / Ion / ION Television, UPtv / UpTV). **Fixed in #15** with
`catalog.clean_network`; the cleaned names arrive with the next refresh.

**Year vs premiere.** 63 English-language movies have a year that differs from their US premiere year. Three 2026
Lifetime premieres show as 2025: *A Very Merry Breakup*, *A Firefighter's Christmas Calendar* and *Christmas at
Mistletoe Hall*. This is the known "work year vs release date" item (F5–F7).

## 4. The Picks Score

| Shelf | Scored | Picks range | Spread (stdev) | Crowd = 0 |
|---|---|---|---|---|
| Hallmark | 479 | 29–43 | 1.1 | 465 |
| Lifetime | 215 | 27–40 | 0.9 | 214 |
| Great American Family | 79 | 28–32 | 0.5 | 77 |
| Netflix originals | 88 | 27–77 | 9.9 | 37 |
| Theatrical | 234 | 19–85 | 13.4 | 103 |

The math is fine for well-known films; the benchmark passes. For TV movies there's no information to work with: the
median movie has 14 TMDB votes. Crowd starts at 1,000 equivalent votes (125 TMDB votes), so it reads 0 and halves the
score. The audience rating is shrunk 90%+ toward the catalog mean. Overall, 91% of published movies carry `low`
confidence. A Hallmark fan sees every Hallmark movie at ~30/100, and `/best/hallmark/` is effectively ordered by vote
count.

**Prototype: shelf score.** Rank each TV shelf against its own peers instead: TMDB rating shrunk toward the *shelf*
average with m = 15, blended 50/50 with the movie's vote-count percentile within the shelf. On the 479 Hallmark movies
that gives 79 distinct values (stdev 17.9) instead of 10 (stdev 1.1). The top of the list (A December Bride, A Princess
for Christmas, Mingle All the Way, Three Wise Men and a Baby, Christmas Getaway, Crown for Christmas) reads like a real
fan list. It could be shown as "#4 of 487 Hallmark movies" rather than a 30.

## 5. Tags and filters

- **Consistency is excellent:** zero kids+horror, kids+grown-ups, family+R, short-but-long, classic-after-1975 or
  two-network conflicts. The few genre/tag mismatches (5 Horror-genre movies without the horror tag, 3 "animated"
  without TMDB's Animation genre) were all judgment calls in past hand reviews.
- **Worth a look:** *Love Hina Christmas Special* (2000) is tagged kids, but the source anime is TV-14 territory.
- **Missing service filters** for the core audience. JustWatch lists Hallmark+ (421 movies via Amazon/Apple channels),
  Philo (600), fuboTV (727), UP Faith & Family (136), Pure Flix / Great American Pure Flix (90) and Lifetime Movie Club
  (53). The filter bar only has the big 9 plus Free.
- **Missing origin shelves:** UPtv (82 premieres), ION (54), BET+, Tubi, Prime Video and Disney+ originals exist in the
  premiere data but have no shelf.

## 6. Search

Before #15 the browse search matched raw substrings of `title + year + original title`.

| Typed | Before | After #15 |
|---|---|---|
| hallmark / netflix / lifetime / hanukkah | 1 / 0 / 0 / 0 | 487 / 147 / 224 / 13 |
| lindsay lohan, jim carrey, candace cameron bure | 0 | after the next refresh (cast) |
| harold and kumar, 4 christmases | 0 | found |
| chirstmas vacation, grinsh, polar expres | 0 | close matches, right movie first |
| ted | 20, Spirited first | 2, Teddy's Christmas first |
| santa claus is coming to town | missed the 1970 Comin' | both versions |

Ranking: with a search and the default sort, the best title match comes first (exact → whole phrase in the title →
all words in the title → other titles or cast → category). `tools/search_check.mjs` pins 12 rules and 28 real
queries in CI.

## 7. Plan

### Now (this week)
1. Re-register the schedules (touch the workflow files) and confirm tomorrow's 4:17 AM run fires by itself. *(Claude)*
2. Disable Actions in the history archive. *(Brent, 1 minute)*
3. Merge #15, then let one refresh fill in cast and clean networks. *(Brent OK → Claude)*
4. Drift-warns-not-blocks for per-movie data tests. *(needs Brent's OK)*
5. Add service filters: Hallmark+, Philo, fubo. *(needs Brent's OK)*

### Next (December)
6. Shelf score for Hallmark / Lifetime / GAF lists and cards ("#4 of 487 Hallmark movies").
7. Actor pages (`/starring/candace-cameron-bure/`): "Candace Cameron Bure Christmas movies" is a huge search, and
   cast makes these pages free to build.
8. Where-to-watch fallbacks: streaming originals with no JustWatch row get "Watch on Disney+" from the premiere. TV
   premieres get "Airs on Hallmark Channel" plus the next airing.
9. Origin shelves for UPtv and ION.

### Later (after the season, before 2027)
10. **IMDb permission** is still the biggest lever for TV-movie scores; follow up on the request.
11. First-party signal: "most opened on North Pole Picks this week" from Umami events. It's our own cookie-free data,
    so it's legal and already collected, and it's a Christmas-specific popularity signal no one else has. Later maybe
    a one-tap "Loved it".
12. Check Trakt's API terms as a licensed second audience source.
13. Release-model redesign (F5–F7): work year vs US premiere, all release events.
14. Hanukkah (and the planned Thanksgiving) sections built on the same scope rules.
