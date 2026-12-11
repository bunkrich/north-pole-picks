# Phase 8: follow-up after Brent's answers (Dec 11, 2026)

Brent answered the six questions at the end of the audit on Dec 11. This file records each answer, what was built
from it, what was left alone and why. Same pins as the rest of the audit. Nothing here is merged or deployed.

## Brent's answers

| # | Question | Brent's answer | Result |
|---|---|---|---|
| 1 | Add the five missing 2026 premieres, and Snow Globe Town's network? | "let's do yes" | Done, with a correction: only three were missing (below) |
| 2 | May Wikipedia override a TMDB premiere date or network? | "yes, if that makes sense" | Five of the seven held corrections applied; two left (below) |
| 3 | When a movie streams a few days before its TV premiere, which date counts? | "yes" | **Not a decision.** The question was either/or, so nothing changed. Still open |
| 4 | Build a second trigger for the daily refresh? | "sure" | Built, as a backup inside GitHub (below) |
| 5 | Rewrite git history to remove the licensed files, or accept and note it? | "sure" | **Not a decision.** Either/or, and rewriting history cannot be undone. Still open |
| 6 | Build R13, R1, R6 and R8 first; leave the coverage rules until after Christmas? | "yeah, let's do that" | R1, R6 and R8 built. R13 not built: the audit's own advice was wrong (below) |

The merge of PR 42 and the deletion of the six `fetched-data` artifacts were asked separately and not answered.
Both are still waiting.

## 1. The missing premieres: three, not five (corrects F-23)

Each title was checked again on Dec 11 against the network's own pages.

| Title in F-23 | What the check found | Source | Result |
|---|---|---|---|
| A Very Merry Detour | On Lifetime's schedule, Saturday Dec 12 | [Lifetime's 2026 schedule](https://www.mylifetime.com/articles/lifetime-holiday-movie-schedule-2026) | Missing. Added by title |
| Letters From Christmas Past | On Lifetime's schedule, Sunday Dec 13. Rotten Tomatoes titles it "Letters From My Christmas Past" | Lifetime's 2026 schedule | Missing. Added by title, with the other title as a second try |
| Another Disaster Holiday | Netflix, 2026. Schedules give Dec 11 or Dec 18; JustWatch has a US page for it | [Den of Geek's 2026 schedule](https://www.denofgeek.com/tv/christmas-movies-tv-specials-full-2026-schedule/) | Missing. Added by title. No date pinned, because the sources disagree |
| A Christmas Rescue | The same movie as **A Rescue Dog for Christmas** (TMDB 1774011), already in the catalog: same two stars, same network, same date | [Great American Family's 2026 page](https://www.greatamericanfamily.com/2026/) | Not missing. "A Christmas Rescue" added as a search alias |
| An Inseparable Christmas | One schedule listed it, in the slot where Lifetime's own schedule has A Very Merry Detour. Lifetime lists no movie by this title | Lifetime's 2026 schedule | Not a separate movie. Nothing added |

**Why by title.** The plan was to look up each TMDB id and add it to `include`. That could not be done from this
session: the TMDB key lives only in GitHub Actions, and TMDB's site puts a bot check in front of its pages, which
was left alone. So `curation.json` has a new section, `include_titles`. Each entry names a title, a year, an
optional second title, a source and a reason. On every refresh the pipeline searches TMDB for the exact title in
that year (and the year either side). A match is treated like an `include` id. Titles TMDB does not have yet are
listed in the run log as `picked_titles_waiting`, so a miss is visible and not silent. One limit: the search
skips a TMDB entry that has no release date yet, so such a title waits until TMDB gives it one.

**Snow Globe Town** (TMDB 1773035): the network, Hallmark Channel, is now a sourced fact (C-099).

**Candidate rule R14 (not built; ask Brent).** A Very Merry Detour was already on the list of TV-schedule titles
the pipeline searches TMDB for, and it still was not added. One of two things is true: TMDB has no entry for it
yet, or TMDB has one and the pipeline dropped it. The pipeline keeps a schedule title only if its TMDB title or
plot contains a Christmas word, and "merry", "holiday" and "detour" are not on that list. The first refresh after
this PR settles which: if the title is found through `include_titles`, the word filter was the cause. The rule
would be: an exact title and year match from a Christmas TV schedule does not also need a Christmas word.

## 2. Wikipedia against TMDB

Working rule used (the judgment is Claude's, under Brent's "yes, if that makes sense"): Wikipedia may override
TMDB when the article states the fact plainly, nothing we hold contradicts it, and the change cannot add a filter
tag on Wikipedia's word alone.

| Id | Movie | Change | Why it makes sense |
|---|---|---|---|
| C-003 | Mickey's Home Alone (2026), rank 62 | Premiere Nov 26 on Disney Jr. (TV), not Nov 27 on Disney+ | The article gives both dates and says which came first |
| C-005 | Home Alone: The Holiday Heist (2012), rank 78 | Network ABC Family, not ABC | Wikidata's broadcaster for the film is the same channel under its later name |
| C-011 | Christmas Do-Over (2006) | Network ABC Family, not ABC | The article names the ABC Family programming block it premiered in |
| C-012 | Fallen Angel (2003) | Premiere Nov 23, 2003, not Mar 23 | A CBS Christmas TV movie; TMDB's date is the same day in the wrong month |
| C-087 | Where God Left His Shoes (2007) | US release Dec 12, 2008, in cinemas | TMDB's date is the 2007 festival screening; the article names the distributor and the US release date |

Left as they are:

- **C-080, C-081 Season of Love (2019).** Wikipedia alone says it had a limited cinema run a week before streaming.
  Applying it would add the "opened in cinemas" tag on one unsourced sentence. When in doubt, leave it out.
- **C-046 Bratz Babyz Save Christmas.** Two Wikipedia pages give two dates. Still a conflict.

## 4. The backup trigger for the daily refresh (F-02, F-14)

**What it does.** The TV airings workflow now ends with one more step, `tools/refresh_nudge.py`. It asks GitHub
when the data refresh last started. If nothing has started in 20 hours (8 days outside December), it starts one.
A run that failed does not count as a start, so a failure is retried at the next airings run. The step can never
fail the airings job.

**Why there.** The refresh workflow's own schedule has never fired on the new repo. The airings workflow's
schedule has: twice on Dec 11 (03:49 and 09:27 UTC). It runs twice a day, so the refresh gets two more chances a
day to start.

**The honest limit.** This is a backup inside GitHub, not an independent trigger. If GitHub stops firing the
airings schedule too, nothing starts. A trigger fully outside GitHub needs a GitHub key stored somewhere else,
and the rule here is that keys live only in GitHub Actions and Netlify. The other outside option is a daily
Claude session, which costs tokens every day. Neither was built. The step has not been run live: a live test
starts a real refresh, which is Brent's call.

**Not built:** the alert when no run starts in 24 hours (F-14). With the backup in place the first sign of
trouble would be the run log; an alert is still worth adding.

## 6. The rules

### R1: how a movie premiered follows its release type (F-05). Built

`premiere.how` said "theaters" on TV specials and "streaming" on cable premieres, because TMDB's release types
are often wrong and our release tag had already been corrected. Now the premiere line follows the corrected tag.
TMDB's own answer is kept beside it as `tmdb_how`.

- On the pinned data: **273 published movies** change. 193 "in theaters" become unknown, 51 become TV, 2 become
  video, and 27 "streaming" become TV.
- 23 disagreements stay on purpose: disc dates, late digital re-releases, premieres that name a streaming service
  (Hallmark+, Hallmark Movies Now), and pinned facts.
- Four TV specials stop showing "In theaters now": What Happened On November 1st?, CMA Country Christmas, 94th
  Annual Christmas in Rockefeller Center, The Christmas Showdown 2.
- Running the rule twice gives the same file, byte for byte.
- A premiere pinned in `curation.json` is never touched.

### R6: the wide cinema date wins over a limited run or an event (F-15). Built

When TMDB lists a premiere night, a festival or a limited run before the wide release, the premiere is now the
wide date. The earlier date is kept as `limited`. Three guards: the movie was not on TV or streaming first; the
wide date is in the same year or the next (a 1954 film does not move to a 2024 re-release); and a date whose
note says premiere, festival, limited, screening, one night, Fathom, preview, re-release or anniversary is never
taken as the wide date.

The effect cannot be counted offline, because the pinned data does not keep TMDB's full date list. The first
live refresh writes the count to the run log as `premiere_wide_over_limited`.

### R8: "Not enough ratings yet" (F-17). Built

A Picks Score that rests on fewer than 25 TMDB votes and no critics score is mostly the site-wide average, so it
says "30" for almost every such movie. Those movies now show **Not enough ratings yet** in place of the number:
on the movie page (with a count of how many people have rated it), in the matcher and on the TV listings. The
how-we-score page explains it. The ranking and the stored score are unchanged; only the label differs.

- **1,519 published movies** switch from a number to the label (1,515 on the main list, 4 Secretly Christmas).
  469 more already said "Not scored yet".
- By rank band on the main list: 9 of the top 100, 27 of ranks 101 to 300, 182 of 301 to 1000, 257 of 1001 to 1500, 722 of
  1501 to 2500, 318 beyond. The nine in the top 100 are all brand-new 2026 premieres.
- A movie with a critics score keeps its number however few votes it has.
- Checked at 430, 1180 and 1920 px in light and dark: the box fits, nothing overflows.
- This one shows as soon as the site is deployed. R1, R6 and the corrections show after the next refresh.

### R13: Hulu and Disney+. **Not built.** The audit's advice was wrong

F-24 proposed: when we list a movie on both Hulu and Disney+, show Hulu only. Before building it, the 16 top-100
movies we list on both were compared with JustWatch's own pages:

| What JustWatch lists | Movies | Examples |
|---|---|---|
| Disney+ itself, and Hulu | 4 | Jingle All the Way, Miracle on 34th Street (1947), The Santa Clause 2, The Santa Clause 3 |
| Hulu and a bundle, no plain Disney+ | 12 | Includes Home Sweet Home Alone, a Disney+ original |

So the rule would hide Disney+ on four movies that are on it, and the "Hulu only" group contains a film Disney
made for Disney+. JustWatch's labels do not settle which service a subscriber finds the movie on. The label stays
as it is. Settling it needs someone to look in the apps, or a clearer source. An empty rule beats a wrong one.

## Checks run

- `ruff check npp tools tests`: clean.
- `python -m unittest discover -s tests -t .`: 397 pass (28 new, in `tests/test_audit_dec11_rules.py`), on the
  pinned data and on the data re-derived locally with the new rules and facts. The local data was restored to the
  pinned copy afterwards.
- `python -m npp build`: 3,214 movie pages. `tools/quiz_parity.py`: 200 of 200 paths match.
  `tools/search_check.mjs`: 28 real queries pass.
- Re-deriving with the new facts: the six agreed corrections land as written.

## What the follow-up cost

The third Dec 11 row of `data/cost-log.csv`, written by `tools/cost_row.py`: **$8.65** for this follow-up, which
brings the session to $58.21 (the row also notes a harness total of $69.57 at its last checkpoint). API list
prices, not Brent's bill. A fourth row covers the last part (the safety fix, the merge, the clean-up and the
post-merge checks): **$20.31**, session total **$78.52** (harness total $90.02 at its last checkpoint). No checker model was used in the follow-up: the lookups were web searches and page reads
in the lead session, and the counts are scripts.

## After the merge (Dec 11, 16:41 UTC)

Brent, in chat: "merge and remove what you need to".

| Step | Result |
|---|---|
| Merge PR 42 | Squash-merged into `main` as `2d878a0` after all checks passed |
| One last change before merging | The R1 check on the real catalog (`PremiereFollowsReleaseInTheCatalog`) now only warns during a refresh, like every other per-movie data check (Brent's Dec 9 safety-net rule). As first written it could have stopped a day's refresh over one odd new TMDB entry |
| Delete the six `fetched-data` artifacts (F-01) | Deleted. Nine artifacts remain (run logs and TV schedule dumps); the audit did not flag those |
| Live site | Checked right after the deploy: the home page, On TV, New and the matcher load; Mickey's Home Alone shows "Not enough ratings yet"; Elf still shows its Picks Score |
| Refresh data | **Not run yet when this was written.** Until it runs, the corrections, R1, R6 and the three premieres are not on the site |
| Licensed files in git history (F-01) | **Not touched.** "Remove" was read as the six artifacts named in the question. Rewriting history cannot be undone and needs its own clear OK |

In the first refresh's run log, look for: `picked_titles_waiting` (premieres TMDB does not have yet),
`premiere_wide_over_limited` (how many premieres R6 moved) and `data_drift` (a per-movie check that warned).

## Still open

| What | Who |
|---|---|
| Run **Refresh data** once (PR 42 is merged, the six artifacts are deleted) | Brent |
| Question 3: which date counts when streaming comes a few days before TV. Decides Christmas by the Spoonful and A Rescue Dog for Christmas | Brent |
| Question 5: the licensed files in git history | Brent |
| R14, and the alert for a refresh that does not start | Brent, then build |
| Nine corrections marked `needs Brent` (ratings on three TV movies, four inclusion calls, Season of Love) and one conflict | Brent |
| Coverage rules R11 and R12 | After Christmas |
