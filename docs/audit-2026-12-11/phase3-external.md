# Phase 3, part B: outside checks (Dec 11, 2026)

What the catalog looks like from outside: the live site, JustWatch's own pages, this season's TV schedules,
Wikidata and Wikipedia. Pinned to public `168b0cb`, data `e7562b7`. Findings continue from `phase3-systemic.md`.

Numbers are in `phase3-justwatch.json`, `phase3-schedule-diff.json` and `phase3-coverage.json`. The list of missing
movies is `docs/deep-check/verified-missing-movies.json`. Saved pages stay outside the repo.

## Summary

| Check | Result |
|---|---|
| Live site vs repo | Same 3,214 movies. 4 "Today/Tomorrow" TV labels were a day old |
| Watch links | Cannot be checked by script: TMDB answers scripts with a bot check. No link points at the wrong movie |
| Where-to-watch vs JustWatch, top 100 | Streaming differs for no known reason on 5 of 97 movies. TMDB's copy is current |
| The 29% with no US option | Real. JustWatch has no option for them either (0 of 18 checked) |
| 2026 schedules (4 sites, 323 titles) | 5 of this season's premieres are not in the catalog |
| Hallmark holiday premieres | 2024: 21 of 42 missing. Other years: 0 to 7 missing |
| Wikidata Christmas films | 573 of 1,594 are not in the catalog; 204 of those have a Christmas word in the title |

## Findings

### F-22 About half of 2024's TV premieres are missing, and a long tail before that (High)

- **Evidence.** Three sources, matched on TMDB id, then title + year. Checked Dec 11, 2026.
  - Hallmark's holiday premieres per year, from
    [Wikipedia's list](https://en.wikipedia.org/wiki/List_of_Hallmark_Channel_Original_Movies_(2020s)):

    | Year | Premieres | In catalog | Missing |
    |---|---:|---:|---:|
    | 2020 | 40 | 32 | 7 |
    | 2021 | 39 | 36 | 2 |
    | 2022 | 43 | 42 | 0 |
    | 2023 | 42 | 40 | 1 |
    | 2024 | 42 | 20 | **21** |
    | 2025 | 24 | 24 | 0 |
    | 2026 | 38 | 35 | 2 |

    (The rest are in the Hanukkah section.) Missing from 2024: Jingle Bell Run, The Santa Class, Five Gold Rings,
    The Christmas Quest, Holiday Mismatch, Leah's Perfect Gift, Trading Up Christmas and 14 more.
  - The catalog holds 135 movies from 2024, against 206 from 2023 and 257 from 2025. Published TV movies: 101 from
    2023, 47 from 2024, 70 from 2025.
  - Wikidata lists 1,594 films with the genre "Christmas film" and a TMDB id. 1,017 are in the catalog, 4 more are
    there under another TMDB id, **573 are not**: 153 from before 1980, 109 from 1980 to 1999, 142 from the 2000s,
    114 from the 2010s, 35 from the 2020s, 20 with no year. 204 of the 573 have a Christmas word in the title by
    the pipeline's own word list (A California Christmas, Angela's Christmas Wish, A Loud House Christmas, Christmas
    Wedding Planner, No Time Like Christmas). The other 316 named ones are leads only: Wikidata's tag is broad and
    also covers films that are just set at Christmas (Stalag 17, On Her Majesty's Secret Service). 53 have no
    English title on Wikidata and are left off the list.
  - TV Insider's holiday calendar page still shows mostly the 2024 slate; about 48 of its movies are not in the catalog.
- **Root cause.** Discovery. `pipeline.fetch` finds movies by 27 TMDB keywords. The title search added on Dec 7
  covers only last year, this year and next year (2025 to 2027). The data shows how much that search matters: in
  2025 and 2026, 53% and 46% of the catalog's movies carry none of the discovery keywords, so only the title search
  found them. For 2024 and earlier that share is 0%: a movie nobody keyworded on TMDB is invisible. 2024 is the
  newest year outside the window, so it has the biggest hole. Not caused by tag rules, AI research, hand edits or
  the refresh.
- **Severity.** High. These are recent, well-known TV movies people search for by name. A search for "The Santa
  Class" or "Nutcrackers" (2024) finds nothing.
- **Affected.** 33 Hallmark premieres confirmed missing (2020 to 2026). By the 2025 share, 2024 alone is likely
  short by 100 to 150 movies. Up to 573 more from Wikidata across all years.
- **Proposed correction.** Rule R11 and R12 below. Until then the confirmed list is banked in
  `verified-missing-movies.json` (557 items, 527 with a TMDB id).
- **Confidence.** High for the cause (read in the code, and the keyword shares fit). High for the Hallmark counts.
  Medium for the Wikidata count as a measure of true gaps, because the tag is broad.
- **Stop it recurring.** A yearly diff against Wikidata by TMDB id in the refresh, with the count in the run log.
  A regression test once the rule exists: a fixed list of known premieres per year must be in the catalog.

### F-23 Five of this season's premieres on the schedules are not in the catalog (High)

- **Evidence.** The 2026 schedules from [TVLine](https://www.tvline.com/2287838/2026-christmas-tv-movie-schedule-hallmark-lifetime-netflix/),
  [Den of Geek](https://www.denofgeek.com/tv/christmas-movies-tv-specials-full-2026-schedule/),
  [TV Insider](https://www.tvinsider.com/shows/calendar/holiday-movie-schedule/) and
  [Geeky Hobbies](https://www.geekyhobbies.com/2026-christmas-tv-and-streaming-schedule/), read Dec 11, 2026. Titles,
  dates and networks only. 323 distinct titles; 219 matched the catalog by script; 104 went to a hand review.
- **The hand review of the 104.**

  | What | Count |
  |---|---:|
  | 2026 premieres not in the catalog | 5 |
  | In the catalog under a longer or different title (the script could not match) | 6 |
  | Older movies not in the catalog (2024 slate and earlier; see F-22) | about 55 |
  | Series episodes, variety specials, sports, parades | about 30 |
  | Not Christmas movies (Frozen II, five Ice Age films, Snow Day) | 8 |

  The five: **A Very Merry Detour** (Lifetime, Dec 12), **Letters From Christmas Past** (Lifetime, Dec 13),
  **An Inseparable Christmas** (Lifetime, Dec 12), **A Christmas Rescue** (Great American Family, Nov 28),
  **Another Disaster Holiday** (Netflix; Geeky Hobbies says Dec 11, Den of Geek says Dec 18).
- **Root cause.** Source data or title matching, not known yet. The pipeline already looks up TV-schedule titles it
  cannot match, and A Very Merry Detour is on that list, so TMDB either has no entry yet or has it under another
  title or year. Needs the next live refresh log to tell.
- **Severity.** High: these air this week.
- **Proposed correction.** Look the five up on TMDB by hand and add them to `include` in `curation.json` (a hand
  fix; needs a TMDB id, which this session could not look up).
- **Confidence.** High that they are missing. Medium on the cause.
- **Stop it recurring.** Run `tools/audit/phase3_schedules.py` against one schedule page weekly in December and put
  the unmatched movie count in the run log.
- **Correction, later on Dec 11 (see `phase8-follow-up.md`).** Three are missing, not five. A Christmas Rescue is
  in the catalog as A Rescue Dog for Christmas (TMDB 1774011): same stars, network and date. An Inseparable
  Christmas is not a separate movie: Lifetime's own schedule has A Very Merry Detour in that slot and no movie by
  that title. The other three are now in `curation.json` under `include_titles`, which the refresh looks up by
  title, so no TMDB id is needed.

### F-24 Where-to-watch matches JustWatch; the blanks are real (Info), with two listing differences (Medium, Low)

- **Evidence.** `tools/audit/phase3_justwatch.py`, JustWatch US pages read Dec 11, 2026 06:41 UTC; our data was
  fetched from TMDB on Dec 10, 14:50 UTC. A page is accepted only when its IMDb id equals ours. 97 of the top 100
  matched (two JustWatch pages carry a different IMDb id than TMDB, one TV special has no page).
- **How far TMDB lags.** Not far. Streaming services (subscription, free, with ads) match exactly on 75 of 97.
  Of the 22 that differ, 17 differ only for the two listing reasons below or for live TV (fubo, Philo: 6 entries,
  they follow the TV schedule). **5 of 97 (5%) differ for no known reason**: both Grinch films (we add Disney+),
  It's a Wonderful Life and A Christmas Carol (1984) (a free service on one side only), and Drummer Boy (2026,
  rank 18), where we show seven options and JustWatch shows none. No top-100 movie had an option on JustWatch that
  we lacked.
- **Are the 29% with no US option real?** Yes. 4 of the top 100 are blank; the 3 found on JustWatch are blank
  there too. Of 60 blank movies sampled across the ranks, 15 have a JustWatch page and all 15 are blank there; the
  other 45 have no JustWatch page at all. In 18 checks, JustWatch never had an option we lacked. The blanks are the
  limit of what JustWatch covers, not a gap in TMDB's copy. The known exception stays the 15 streaming specials
  in F-21.
- **Listing difference 1: Disney+ (Medium).** For 12 entries in the top 100 we show Disney+ where JustWatch lists
  the movie on Hulu and shows Disney+ only as a Disney+/Hulu bundle (Four Christmases, A Bad Moms Christmas, Home
  Alone 3). TMDB flattens the bundle into a plain "Disney Plus" entry. 39 published movies have both Hulu and
  Disney+. Root cause: source data. Whether a Disney+ only subscriber can play them is a question for Brent to
  settle in the app; a rule would be simple either way (R13).
- **Listing difference 2: YouTube and Google Play (Low).** JustWatch's pages no longer list YouTube or Google Play
  Movies as stores at all. TMDB still returns them: 240 rent and buy entries in the top 100, 1,071 published
  movies, and for 6 movies they are the only option. Root cause: source data. The movies may still be for sale on
  YouTube; nothing here proves they are not.
- **Stop it recurring.** Keep the script; run it on the top 100 once a season. A per-movie check date (Phase 5).

### F-25 Watch links cannot be checked by script (Info)

- **Evidence.** Every watch link is a TMDB watch page (`themoviedb.org/movie/<id>/watch?locale=US`). TMDB answers
  scripts and a headless browser with a bot check (HTTP 403), which this audit did not work around. Phase 2 found
  0 links that point at another movie's id and 0 providers without a link.
- **Root cause.** A monitoring gap by design of the source.
- **Proposed correction.** None. A stale link can only come from a deleted TMDB id, and the refresh already drops
  those (`gone` in the run log).

### F-26 The live site matches the repo; "Today" labels go stale without a daily build (Low)

- **Evidence.** `https://northpolepicks.com/movies.json` on Dec 11, 2026: 3,214 rows, the same ids as a local build
  of the pinned commits. 4 rows differ, all in the TV label ("Tomorrow" where it is now "Today").
- **Root cause.** The label is written at build time and the site is rebuilt only when something is pushed. With
  the scheduled refresh not firing (F-02), a day can pass with no build.
- **Proposed correction.** Fixed by fixing F-02. No separate change.

## More rule candidates (ask Brent before building)

| # | Rule | Fixes | Movies |
|---|---|---|---:|
| R11 | Run the title search once for every year back to 2000 (a one-time backfill), then keep the 3-year window | F-22 | likely several hundred |
| R12 | Use Wikidata's Christmas-film list (by TMDB id) as one more discovery source on each refresh | F-22 | up to 573 |
| R13 | When a movie has both Hulu and Disney+, show it as Hulu (or label Disney+ as "with Hulu") | F-24 | 39 |

**Later on Dec 11 (see `phase8-follow-up.md`):** R13 was checked against JustWatch before building and was not
built. Of 16 top-100 movies we list on both services, JustWatch lists Disney+ itself on 4, and the other 12
include a Disney+ original. The rule would hide Disney+ on movies that are on it.

Both R11 and R12 only add candidates. Each still has to pass the inclusion rules (a Christmas word, the minimum
runtime, the held-back check), so they cannot let in a non-Christmas movie on their own. They will add many
low-vote titles to the tail, which makes F-17 (most scores say 30) more visible.

## Questions for Brent from this part

1. Build R11 and R12 now, before Christmas, or bank the list and build after the season?
2. Disney+: does a Disney+ only subscriber get the Hulu titles in the app today? That decides R13.
3. The five premieres in F-23 need TMDB ids. OK to add them to `include` once looked up?
