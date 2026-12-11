# Phase 3: systemic review (Dec 11, 2026)

Why the data goes wrong, traced to a cause. Part A was done from the code, the pinned data and the past audit
files. Part B (the outside checks) is at the end.

Pinned to public `168b0cb`, data `e7562b7`. Findings continue the numbering from Phase 2.

## Where errors come from

Phase 1 found 14 wrong premieres in 87 checkable. Sorted by cause:

| Cause | Count | Examples |
|---|---:|---|
| Source data: TMDB's date is not the real US debut | 8 | The Family Man (a Dec 12 premiere screening, wide on Dec 22), Fallen Angel (March for November), Small Town Christmas (a later airing) |
| Our rules: two fields that disagree (F-05) | 3 | Ice Age: A Mammoth Christmas marked "theaters" |
| No rule yet: streaming a few days before TV, or the reverse | 3 | Mickey's Home Alone, two Great American Pure Flix titles |
| AI research, hand edits, refresh overwriting a correction | 0 | |

So for dates the main cause is the source, then our own rules. Hand edits and the refresh were not a cause
in the sample, and Phase 2 found no correction lost to a refresh.

## Findings

### F-15 The premiere is "the earliest US date of any kind" (Medium)

- **Evidence.** `npp/catalog.py` `_premiere` takes the earliest US date among TMDB's limited-cinema, cinema, digital
  and TV types. Phase 1: 16.1% of checkable premieres wrong (90% interval 10.7 to 23.6). Checked Dec 11, 2026.
- **Root cause.** The earliest date is often not the debut people mean: a premiere screening before the wide
  release, a digital date entered a day early, or a TMDB typo. Only one date is kept, so nothing can be cross-checked
  later and nobody can tell what kind of date it was.
- **Affected.** By the sample, roughly 400 of the 2,539 published premieres (270 to 600).
- **Proposed correction.** Keep TMDB's release type with the date (Phase 5). Rule candidates for Brent: prefer the
  wide cinema date over a limited one when both exist, and flag a movie when its TV date and digital date are
  within a week of each other. Pin the confirmed sample errors as facts (Phase 4 list).
- **Confidence.** Medium. The sample checks rest on search summaries.
- **Stop it recurring.** Record the release type, and add the cross-field test from F-05.

### F-16 Most ratings on TV movies are cinema-style codes (Medium)

- **Evidence.** 1,560 published movies debuted on TV. 615 have a certification. 514 of those (84%) are G, PG or
  PG-13, which are cinema ratings (397 are "G"). Only 22 carry a TV rating, and 31 of the 44 hand-pinned ratings are
  TV ratings. Every Phase 1 checker flagged the plain "G" on Hallmark and Great American Family movies.
- **Root cause.** TMDB's US field is built for cinema ratings. Contributors enter "G" for a movie that aired as
  TV-G. The code takes whatever is there. The Dec 6 Gemini audit note says the same.
- **Affected.** 514 movies show a cinema rating they never received. 945 TV movies show none.
- **Proposed correction.** Decide with Brent: leave as is, show nothing for TV movies unless a TV rating is
  sourced, or show the TV form (G as TV-G). The third is a guess, so it is not proposed. Fill real ratings from
  Wikidata where it has them (script, needs the network).
- **Confidence.** High on the numbers.
- **Stop it recurring.** Record the source of each certification (Phase 5), so a guessed "G" and a checked one
  can be told apart.

### F-17 The Picks Score says "30" for most of the catalog (Medium)

- **Evidence.** 2,669 published main-list movies have a score. 2,239 of them (84%) score 29, 30 or 31, and 1,746
  are exactly 30. 607 movies with 1 to 4 TMDB votes show 30. Confidence is "low" on 2,922 of 3,138. The median
  movie has 13 votes. The top of the list is sound: the benchmark test passes and the top 25 read as expected.
- **Root cause.** With IMDb off, the audience part rests on TMDB alone. Few votes pull a movie to the catalog
  average (by design), and the crowd part is 0 below 125 votes. The number is right as maths and says nothing.
  The Dec 9 audit found the same and added a shelf rank for Hallmark, Lifetime and Great American Family.
- **Affected.** 84% of scored movies.
- **Proposed correction.** A display rule for Brent: below a vote floor, show "Not enough ratings yet" in place
  of a number. A floor of 25 votes would cover 1,992 movies. The ranking order would not change.
- **Confidence.** High on the numbers. The fix is a judgement call.
- **Stop it recurring.** Add "share of scored movies within 1 point of the most common score" to the run log.

### F-18 Hand-only tags thin out with rank (Medium)

- **Evidence.** Share of movies with the tag, top 100 against ranks 1501 to 2500: sequel 18% and 3%; Black leads 3%
  and 2% (0% past 2500); musical 12% and 2%. Phase 1 found 7 missing tags on 6 of 120 movies, 5 of them past rank
  1500. Tag overrides exist on 45% of the top 100 and 18% of the tail.
- **Root cause.** `black-leads` and `latino-leads` are hand-only (100% hand-added). Sequel, musical, concert,
  fake-dating and true-story lean on hand adds for 29% to 58% of their movies. The hand work followed the audits,
  and the audits covered ranks 1 to 1500.
- **Rule quality, from the overrides.** Rules that miss most: fake-dating (58% hand-added), concert (52%),
  true-story (50%), musical (39%), tearjerker (38%), faith (33%), sequel (29%). Rules that false-alarm most:
  mystery (28% of rule hits removed), sci-fi (26%), true-story (25%), tearjerker (17%), dogs (17%), wedding (15%),
  swap (14%), Santa (11%). Both are floors: they only count what a reviewer already caught.
- **Proposed correction.** Rule candidates for Brent: (1) store TMDB's collection id, which gives sequels and
  franchise order by script; (2) targeted passes of ranks 1501+ for the four thin tags, not a full re-audit.
- **Confidence.** Medium.
- **Stop it recurring.** Record which rule made each tag (Phase 5), so a false-alarm rate per rule can be measured.

### F-19 Inclusion is sound; a few items need a decision (Low)

- **Evidence.** Phase 1: 1 inclusion error in 117. 157 published movies are in on a weaker word (holiday, mistletoe,
  nutcracker, noel) plus a Christmas keyword; the top 45 by rank were read and all but one are Christmas movies.
- **Items.** (1) Harry Potter and the Chamber of Secrets is on the main list at rank 14 with a Picks Score of 76.
  Sorcerer's Stone is a "Secretly Christmas" pick. The same treatment would fit. (2) 12 titles look like
  non-movies: three making-ofs, a sports blooper reel, a "top 12 Christmas movies" video, a 179-minute fireplace
  video, two sing-alongs. The list is in `proposed-corrections.json`.
- **Root cause.** The keyword plus word rule cannot tell a Christmas scene from a Christmas movie, or a featurette
  from a film.
- **Proposed correction.** Hand decisions on the 13. Rule candidate: hold back titles with "making of",
  "bloopers", "fireplace" or "yule log" for review, the way title-search hits with nothing behind them are held.
- **Stop it recurring.** That rule.

### F-20 What past AI audits teach (Info)

Numbers from the four tag-audit files and the research check file in `docs/`:

| Pattern | Evidence |
|---|---|
| A proposal from one AI is right about a quarter of the time | applied: 24%, 8%, 32%, 25% across the four rounds |
| A proposal two AIs make on their own is usually right | applied: 58% (round 1), 83%, 95%; three AIs: 100% |
| Definitions in the prompt matter more than the model | round 2 (no definitions) 5% applied; round 3 (definitions) 50% to 81% |
| Claude 81% to 100%, ChatGPT 68% to 86%, Gemini 46% to 50% (rounds 3 and 4) | Gemini proposes the most and is right half the time |
| AI research gets worse with rank | second check: 93% of facts fine in the first batch, 67% in the last |
| The same gaps are re-found by every audit | certification missing: 58% (Dec 7), 60% (Dec 9), 60% (today). Schedules not firing: open since Dec 9 |
| Release-type fixes keep being put off | "batched for later" in rounds 3 and 4; 78 changes still held |

What follows from it: take two-AI agreement as the bar for unsourced tag changes, always send definitions, and
keep a list of open systemic items so the next audit does not re-find them.

### F-21 Where-to-watch: the pipeline is US-only and correct; the blanks are mostly the tail (Medium, part measured)

- **Evidence.** `_providers` reads only the US block of TMDB's watch data. 932 published movies have no US option
  and none of them has a watch link, so TMDB has no US entry at all. Who they are: 229 older non-English films,
  188 from 2025 and 2026 that are already out, 21 not out yet, 94 obscure English titles with no IMDb id, 94 shorts
  and specials, 47 from before 1980, 259 other English movies from 1980 to 2024. Only 4 of the top 100 are blank.
- **Known gaps.** 15 blanks premiered on a streaming service that almost certainly still has them (The Simpsons
  special on Disney+, Captain Underpants on Netflix, Family Guy on Hulu). JustWatch files these under the TV
  series, so the movie entry has no offers.
- **Proposed correction.** Part B measures the rest against JustWatch's own pages.
- **Stop it recurring.** A per-movie check date (Phase 5), and the run log already counts blanks.

## Code rules that could fix patterns (ask Brent before building)

| # | Rule | Fixes | Movies |
|---|---|---|---:|
| R1 | `premiere.how` follows the corrected first-release type | F-05 | 298 |
| R2 | Leave fubo and Philo out of "just added and just left" | F-04 | 82 events a day |
| R3 | Standard names for network variants; unknown names counted in the run log | F-06 | about 115 |
| R4 | Show the Wikidata broadcaster when a TV premiere names no network | fill | 37 |
| R5 | Sort co-directors before cutting to three | F-08 | about 60 |
| R6 | Prefer the wide cinema date over a limited one | F-15 | to be counted on a live refresh |
| R7 | Store TMDB's collection id (sequels, franchise order) | F-18 | to be counted on a live refresh |
| R8 | "Not enough ratings yet" below a vote floor | F-17 | 1,992 at a floor of 25 |
| R9 | Hold back making-ofs, blooper reels and fireplace videos for review | F-19 | 12 now |
| R10 | Fill certification and broadcaster from Wikidata by TMDB id | F-16, fill | to be counted on a live refresh |

None of these is built. Hand fixes that no rule would cover are in `proposed-corrections.json`.

## Part B: outside checks

See `phase3-external.md` (findings F-22 to F-26, rules R11 to R13).
