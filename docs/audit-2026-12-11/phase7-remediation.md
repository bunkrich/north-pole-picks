# Phase 7: remediation plan

Written 2026-12-11. Ordered by what a visitor sees: this season's movies and the top of the list first.
"Most viewed" uses Wikipedia page views for November 2026 (CC0) as a stand-in; the site's own analytics are not
readable from here. 98 of the 100 most-viewed movies are inside rank 1 to 300, so rank and views agree.

Nothing below has been merged or deployed. Items marked **Brent** need a decision first.

**Update, later on Dec 11.** Brent answered the questions; `phase8-follow-up.md` has the detail. Done in the PR:
item 1 (three premieres, not five: two were not missing), item 4 (as a backup inside GitHub), rules R1, R6 and R8,
and five of the corrections in section 4 plus Snow Globe Town's network. R13 was checked and not built. Still
waiting for Brent: items 2, 5 and 6, and nine corrections. The tables below are as first written, with a
"Now" note where something changed.

## 1. This week (before Christmas)

| # | What | Why now | Who | Size |
|---|---|---|---|---|
| 1 | Add the 5 missing 2026 premieres (F-23): A Very Merry Detour (Lifetime, Dec 12), An Inseparable Christmas (Lifetime, Dec 12), Letters From Christmas Past (Lifetime, Dec 13), A Christmas Rescue (Great American Family, Nov 28), Another Disaster Holiday (Netflix, sources say Dec 11 or Dec 18) | Three air this weekend and a visitor searching for them finds nothing | **Brent**: OK to add. Then a session with TMDB access looks up the ids and adds them to `include`. **Now:** agreed and done by title for the three that are really missing | Small |
| 2 | Merge this audit's fix PR, then run **Refresh data** once by hand | 78 corrections on 63 movies, 7 in the top 300. They only show after a refresh | **Brent**: OK to merge. **Now:** merged on Dec 11 (`2d878a0`) and refreshed the same day (status ok) | Small |
| 3 | Decide the 14 corrections marked `needs Brent` (list in section 4). **Now:** 5 applied, 9 left | 2 are in the top 100 and one is a 2026 premiere (Mickey's Home Alone) | **Brent** | Small |
| 4 | Make the daily refresh start (F-02): a second trigger that does not rely on GitHub's schedule, and an alert when no run starts in 24 hours (F-14) | In December the where-to-watch data and new premieres go stale each day a run is missed. Only hand-started refreshes have run on the new repo; re-checked at 15:01 UTC on Dec 11, today's 09:23 UTC slot passed with no run | **Brent**: OK to build. **Now:** the backup trigger is built; the alert is not | Medium |
| 5 | Delete the 6 `fetched-data` artifacts (F-01) | They hold licensed data and can be downloaded until they expire on Dec 16 | **Brent**: OK to delete. **Now:** deleted on Dec 11 | Tiny |
| 6 | Decide on the licensed files in this public repo's git history (F-01): rewrite history, or accept and note it | Licensing. The files are gone from the current tree but 8 old commits still hold them | **Brent** | Medium |

## 2. Rules that fix many movies at once (ask first, then build)

Ordered by how many visitors see the effect. Counts are movies affected on the pinned data.

| Rule | What it does | Finding | Movies | Seen where |
|---|---|---|---|---|
| R13 | When a movie has both Hulu and Disney+, show Hulu (or label Disney+ "with Hulu"). **Now: not built**, it would hide Disney+ on movies that are on it | F-24 | 39 | Where to watch, top of the list |
| R1 | `premiere.how` follows the corrected release type. **Now: built** (273 aligned) | F-05 | 298 | "Premiered on TV / in theaters" lines, release filters |
| R6 | Prefer the wide cinema date over a limited or event date. **Now: built** | F-15 | counted on a live refresh | Premiere dates of well-known films |
| R8 | Show "Not enough ratings yet" below a vote floor. **Now: built**; 1,519 movies switch (a critics score keeps the number, and 469 already said "Not scored yet") | F-17 | 1,992 at a floor of 25 | Movie pages, the matcher and TV listings (cards never showed the score) |
| R3 | Standard names for network variants; count unknown names in the run log | F-06 | about 115 | Network line and filters |
| R4, R10 | Fill a missing network and US rating from Wikidata by TMDB id | fill | 37 networks; ratings counted on a live refresh | TV movies |
| R2 | Leave fubo and Philo out of "just added and just left" | F-04 | 82 events a day | The changes list |
| R9 | Hold back making-ofs, blooper reels and fireplace videos for review | F-19 | 12 | Search and the long tail |
| R5 | Sort co-directors before cutting to three | F-08 | about 60 | Movie pages; stops daily noise |

## 3. Coverage (bigger change; after Christmas unless Brent says otherwise)

| Rule | What it does | Finding | Movies |
|---|---|---|---|
| R11 | Run the title search once for every year back to 2000, then keep the 3-year window | F-22 | likely several hundred; 21 of 42 Hallmark 2024 premieres are missing today |
| R12 | Use Wikidata's Christmas-film list (by TMDB id) as one more discovery source | F-22 | up to 573 |

Both add movies, which is a catalog change and not a correction. Leads are banked in
`docs/deep-check/verified-missing-movies.json` (557 items, 527 with a TMDB id).
A smaller step that could go first: add only the 33 missing Hallmark premieres from 2020 to 2026.

## 4. Decisions waiting for Brent from `proposed-corrections.json`

| Id | Movie | What | Why it waits |
|---|---|---|---|
| C-003 | Mickey's Home Alone (2026), rank 62 | Premiere Nov 26 on Disney Jr. (TV), not Nov 27 on Disney+ | Wikipedia against TMDB. **Now: applied** |
| C-005 | Home Alone: The Holiday Heist (2012), rank 78 | Network ABC Family, not ABC | Wikipedia against TMDB. **Now: applied** |
| C-011 | Christmas Do-Over (2006) | Network ABC Family, not ABC | Wikipedia against TMDB. **Now: applied** |
| C-012 | Fallen Angel (2003) | Premiere Nov 23, 2003, not Mar 23 | Wikipedia against TMDB. **Now: applied** |
| C-080, C-081 | Season of Love (2019) | A limited cinema run a week before streaming, and the "theatrical" tag | Wikipedia against TMDB. **Now: still held**, it would add a filter tag on Wikipedia's word alone |
| C-087 | Where God Left His Shoes (2007) | US release Dec 12, 2008; our date is the festival screening | Wikipedia against TMDB. **Now: applied** |
| C-032, C-077, C-078 | One Starry Christmas, All I Want for Christmas (2013), Christmas with the Andersons | TV ratings in place of film ratings | Rotten Tomatoes against TMDB |
| C-018, C-028, C-053 | Silent Night, Lonely Night; Thank God: Christmas at Keller Ranch; Tony, Shelly and the Magic Light | Judged "marginal" Christmas movies | Inclusion is Brent's call |
| C-098 | 31 Minutes: One Hot Christmas, Making Of | Exclude: a making-of | Inclusion is Brent's call (R9) |

One conflict stays open: C-046 Bratz Babyz Save Christmas (two Wikipedia pages give Nov 4 and Nov 5, 2008).

### Late leads (after the blind check; read against the source, not applied)

A note added to the audit task in Brent HQ on Dec 11 ("Kim live QA") named two of this season's premieres. Both
were opened and read on Dec 11. Neither is in `proposed-corrections.json` or in the PR: they arrived after the
blind check, so they wait for Brent's word.

| Movie | TMDB id | What the network's own page says | What would change | Why it waits |
|---|---|---|---|---|
| Snow Globe Town (2026) | 1773035 | [Hallmark Channel](https://www.hallmarkchannel.com/snow-globe-town): premieres Saturday December 12, 8/7c, a Hallmark Channel original; on Hallmark+ the next day | Add the missing network, Hallmark Channel. Date and "TV" already match. Same kind of fix as C-007 | Brent's OK to add it to the PR. **Now: applied** (C-099) |
| Christmas by the Spoonful (2026) | 1682440 | [Great American Media](https://www.greatamericanfamily.com/2026/): world premiere streaming Friday December 4 on Great American Pure Flix; on Great American Family Sunday December 6 | Nothing yet. We show the Dec 6 TV premiere | The open rule question: which date counts when streaming comes a few days before TV |

## 5. Holes that remain, by field and rank band

Share of published movies with the field filled, on the pinned data (full table: `phase1-fill-rates.json`).

| Field | 1-100 | 101-300 | 301-1000 | 1001-1500 | 1501-2500 | 2501+ | Can a script fill it? |
|---|---|---|---|---|---|---|---|
| US rating | 89% | 74% | 40% | 34% | 23% | 11% | Partly: Wikidata by TMDB id (R10). The rest is research |
| Premiere (date and how) | 100% | 97% | 94% | 89% | 73% | 54% | No: TMDB has no US release for these. Research |
| Network known (TV movies) | 85% | 85% | 89% | 85% | 71% | 36% | Partly: Wikidata broadcaster (R4), 37 now |
| Any US watch option | 96% | 96% | 93% | 84% | 62% | 37% | No. The blanks are real (F-24): JustWatch has none either |
| Trailer | 97% | 91% | 80% | 69% | 48% | 27% | No |
| TMDB rating with 25+ votes | 90% | 86% | 72% | 44% | 15% | 2% | No. R8 says so honestly instead of showing 30 |
| Critics score (Rotten Tomatoes via Wikidata) | 68% | 45% | 7% | 2% | 1% | 0% | Already filled by script where Wikidata has it |
| Runtime, cast, director, poster, overview | 100% | 99-100% | 99-100% | 99-100% | 97-99% | 86-98% | Complete enough |
| Content advisories | 0% | 0% | 0% | 0% | 0% | 0% | Unknown: needs one live TMDB answer (F-07) |
| Research: set in | 76% | 68% | 35% | 26% | 21% | 9% | No: deep check |
| Research: filmed in | 66% | 49% | 28% | 22% | 15% | 8% | No: deep check |
| Research: fun facts | 93% | 83% | 54% | 49% | 51% | 28% | No: deep check |
| Research: sequel and source links | 67% | 54% | 29% | 21% | 17% | 5% | Partly: TMDB collection id (R7) |

Among the 100 most-viewed movies: 4 have no US rating, 3 no premiere, 1 a TV premiere with no network, 5 no US
watch option, 1 no trailer. Among the 300 most-viewed: 38, 12, 15, 16 and 21. That is the shortest list with the
most readers, and the place to spend research first.

**Provenance** (share of values that carry a source and a date checked): premiere 6.8%, US rating 3.4%, release
type 2.0% before this audit; every other value is "TMDB, date unknown". 837 of 978 logged tag changes have no
source. `phase5-data-model.md` is the proposal to close this; nothing in it is built yet. This PR adds 40 sourced
facts and 38 tag overrides whose source is in the change-log row.

## 6. Research still open

| What | Size | Note |
|---|---|---|
| Deep check files 03 to 17, and ranks 1661 to 1700 of file 02 | about 1,540 movies | No results exist yet |
| 673 deep check claims on hosts this session could not open | 160 movies | A second pass needs about 25 more hosts allowed (F-27) |
| The pilot's results (`docs/deep-check/pilot-2026-12-10-batch1.json` to `batch4.json`) | 100 movies, ranks 1001 to 1100 | Not reconciled in this pass: Phase 4 covered the Brent HQ sub-pages. Same scripts would do it |
| Ranks 1 to 1000 and 1101 to 1500 | 1,400 movies | No deep check is planned for them: the files start at rank 1501. The top of the list has the tag audits and this audit's sample only |
| The Gemini "missing Christmas movies" list | | Not found in Brent HQ; the task is still open |
| Watch links | all | Cannot be checked by script (bot check, F-25) |

## 7. What this pass cost

Model use, as reported by the tool for each checker (tokens in and out, including cached reads). No model was
used for anything a script could do: Phases 2, 3 and 5 and most of Phase 4 are scripts.

| Step | Movies or claims | Checker tokens | Per 100 movies |
|---|---|---|---|
| Phase 1: full check of every field for a sampled movie, from web search | 120 movies | 771,662 | about 643,000 |
| Phase 4: read a deep check claim against a saved copy of its source | 603 claims (160 movies plus 24 leads) | 1,318,428 | about 757,000 (at the 3.6 checkable claims per movie we had; 2,186 per claim) |
| Phase 6: blind check of a correction | 18 corrections | 112,167 | about 6,200 per correction |

So checking another 100 movies end to end the way this pass did (research, then verify against the source) costs
about 1.4 million checker tokens, plus the lead session. If every claim's source could be opened (7.8 claims per
movie instead of 3.6), verification alone would be about 1.7 million per 100 movies.

The lead session's measured use is in the two Dec 11 rows of `data/cost-log.csv`, written by `tools/cost_row.py`
from the session's own record. The first row (66.6 million tokens re-read from cache, 1.12 million written to
cache, 375,000 output tokens) has no dollar figure, because the script had no list price for the session's model at
that point. The wrap-up row prices the session from the harness total: **session total $49.56** (the row also
notes a harness total of $60.92 at its last checkpoint). These are API list prices, not Brent's bill. The script
does not say whether the checkers' tokens are inside that total, so the per-100-movies figures above stay in tokens.
