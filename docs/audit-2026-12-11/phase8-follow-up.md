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
| Refresh data | Run once at 16:48 UTC with Brent's go-ahead (results below) |
| Licensed files in git history (F-01) | **Not touched.** "Remove" was read as the six artifacts named in the question. Rewriting history cannot be undone and needs its own clear OK |

### The first refresh with the new rules (Dec 11, 16:48 to 16:57 UTC)

Status `ok`, no `data_drift`. 3,533 movies, 3,219 published (5 added, 1 removed). Compared with the data from
before the merge:

| What | Result |
|---|---|
| Hand-picked titles | **2 of 3 found and published:** A Very Merry Detour (TMDB 1799525, Lifetime, Dec 12) and Another Disaster Holiday (TMDB 1780021, Netflix, Dec 16). Letters From Christmas Past is in `picked_titles_waiting`: TMDB has no dated entry under either title yet. The refresh tries again every run |
| The agreed corrections | All landed as written, including the six from the follow-up |
| R1 | 273 premiere lines aligned, the same count and split as predicted offline |
| R6 | `premiere_wide_over_limited`: 29 (22 published: 11 on the main list, 11 Secretly Christmas). Read one by one, they are the known cases: Die Hard (Jul 15 to Jul 22, 1988), The Nightmare Before Christmas (Oct 13 to Oct 29, 1993), The Holdovers (Oct 27 to Nov 10, 2023), It's a Wonderful Life (Dec 20, 1946 to Jan 7, 1947). Median gap 14 days |
| Picks Score | Changed by one point on 34 movies and appeared on 2, from new votes. Nothing from the rules |

**R14 now has its evidence.** Neither found premiere has a Christmas word in its TMDB title or plot ("merry",
"holiday" and "disaster" are not on the list). A Very Merry Detour was on the TV schedule's unmatched list, TMDB
has it under that exact title, and the pipeline still dropped it. So the word filter was the cause, and without
`include_titles` both would still be missing. The rule to ask Brent about: an exact title and year match from a
Christmas TV schedule does not also need a Christmas word.

**One R6 case to tighten later.** An unpublished 1966 film moved 417 days, to what reads as a re-release the
next year. The "same or next year" guard allowed it. A cap of about six months on the gap would stop that. No
published movie is affected.

**Live site, checked at 17:00 UTC after the rebuild.** A Very Merry Detour and Another Disaster Holiday have
pages. Snow Globe Town says "Premieres Dec 12, 2026 on Hallmark Channel". Mickey's Home Alone says Nov 26 on
Disney Jr.

**One typo from a correction.** That last page read "on Disney Jr.." because the network's name ends in a
period and the sentence adds one. It is the only page affected. Fixed in code (`seasons.premiere_sentence`) with
a test. Merged in PR 43 (below).

**Not from this change:** the one movie removed is Harry Potter and the Chamber of Secrets (2002), which was on
the main list. No curation entry names it, so the likely cause is that TMDB no longer tags it with a Christmas
keyword. Its page is gone from the site.

## Brent's next three answers (Dec 11, afternoon)

Brent, in chat, to three numbered questions: "1. yes sure 2. remove it 3. yes".

| # | Question | Answer | Result |
|---|---|---|---|
| 1 | Show both dates when streaming comes before TV? | "yes sure" | Built (below). This closes question 3 from the first round |
| 2 | The licensed files in old git history: remove them? | "remove it" | **Decided: remove.** Not done yet, and it is a bigger job than one rewrite (below) |
| 3 | Open a small pull request for the doubled-period fix, the refresh results and the cost rows, and merge it when green? | "yes" | PR 43, squash-merged into `main` as `52e97f5` |

### Two debuts: both dates shown

**What changed.** A premiere can carry a second debut, `then`: `{"date", "how", "where"}`. The first US date
stays the premiere. The movie page adds a second line:

- Christmas by the Spoonful: "Premiered Dec 4, 2026 on Great American Pure Flix." then "TV premiere Dec 6, 2026 on
  Great American Family."
- Snow Globe Town: "Premieres Dec 12, 2026 on Hallmark Channel." then "Streaming from Dec 13, 2026 on Hallmark+."

On `/new/` the card keeps one date (the first) and answers to both the TV and the Streaming chip. The TV guide
gets the TV day, not the streaming day (`airings.from_tmdb`). A listing on either network still matches the movie.

**Where the dates come from.** Only the network's own page, entered as curation facts. TMDB keeps one debut.

| Source | Movies | How |
|---|---|---|
| [Great American Media's 2026 lineup](https://www.greatamericanfamily.com/2026/), read Dec 11 | 17 | `tools/audit/streaming_first.py` reads a saved copy of the page. 18 entries give both a Pure Flix date and a Great American Family date; 17 are in the catalog. The 18th is the 2025 cinema film The Christmas Ring, which is a different release and was left alone |
| [Hallmark's Snow Globe Town page](https://www.hallmarkchannel.com/snow-globe-town), read Dec 11 | 1 | By hand: "Streaming Next Day on Hallmark+" |

Seven of the 17 already had a TV-date fact from the Dec 7 and 8 network research (source: TVLine). Those TV dates
match the network's page, so nothing conflicts: the TV date moved to the second line and the network's page is now
the source. Rows are in `data/curation-log.csv` (PR 44).

**One side effect, a correct one.** Letters This Christmas had no network before. It now has the Great American tag.

**Guard.** `pipeline.apply_facts` refuses a `then` that is the same kind as the premiere, earlier than it, has no
network, or has an unknown key. A test reads every `then` in `curation.json` and checks its source is the
network's own site.

**Not done, on purpose.** Other Hallmark premieres also stream the next day on Hallmark+, but only Snow Globe
Town's page was read. No rule adds a line without a source.

**The facts show on the site after the next Refresh data run.** The code ships with the merge; a fact reaches
the data only when the refresh re-applies curation.

Checks: lint clean, 410 tests pass (on the pinned data and on a local re-score), build 3,219 pages, quiz parity
200/200, search check 28 queries. Movie page and `/new/` chips checked at 430, 1180 and 1920 px, light and dark,
on a local build of the re-scored data: no sideways scroll, both lines readable, the chips filter correctly.

### Licensed files in git history (F-01): decided, not done yet

Brent decided to remove them. Before touching anything the whole repo was measured on a scratch copy (Dec 11):

| Where the files still are | Count |
|---|---|
| Commits on `main` | 8 (Dec 8 and 9) |
| Commits across every branch and pull request | 83 |
| Branches with the files in their history | all 40 |
| Branches where the files are in the current folder view | 23 |
| Pull request records (GitHub keeps each PR's commits forever) | 43, of which 22 show the files |
| Forks | 0 |

So rewriting `main` alone would not remove them. Anyone could still open an old branch or an old pull request.

**Rehearsed, not pushed.** `git filter-repo --invert-paths` over the five paths on a scratch copy of `main`:
63 commits before and after, the final folder contents identical (same tree id), no licensed path left. Every
commit id changes.

**What a full removal needs.** Two ways, both end with the files gone:

| | A. Rewrite and clean up | B. Re-create the repo (as on Dec 8) |
|---|---|---|
| Steps | Rewrite `main` (force-push). Delete the 39 other branches. Ask GitHub Support to purge the old pull request records and unreachable commits | Archive this repo privately, make a new public one with a single fresh commit |
| Keeps | Settings, secrets, the Netlify link, the schedules | Nothing; all must be set up again |
| Loses | Old commit ids. Old pull request pages lose their code views | All pull requests and issues (kept in the private archive) |
| Risk | Low for the site: the folder contents do not change. Depends on GitHub Support for the last step | Higher: after the Dec 8 re-creation the daily schedule never fired (F-02) |

Recommended: **A, after Christmas**, at a quiet hour right after a refresh, with the workflows paused for a few
minutes. Of the 39 other branches, 31 are exactly a merged pull request. The other 8 need a look first: PR 33
(open, a cost-log row), four closed and unmerged fix branches, `private-data`, and two branches with no pull
request (`claude/tag-audit-round2`, `fix/refresh-keeps-facts`).

Nothing was deleted, rewritten or pushed for this. It needs Brent's go on the day, because a force-push to
`main` cannot be undone, and the request to GitHub Support has to come from the repo owner.

## Brent's answers in the evening (Dec 11, question deck)

Brent answered a deck of questions in the Brent HQ review chat on Dec 11. Each answer and what it did:

| Question | Brent's answer | Result |
|---|---|---|
| Add the missing 2026 premieres? | "Yes, add all 5 now" | Already done this morning: only three were missing (section 1). Nothing new to add |
| The nine corrections marked `needs Brent` | "Apply all of Claude's recommendations" | See the table below |
| Do Hallmark Hall of Fame movies on CBS, ABC or NBC count as `hallmark`? | "Yes, HHOF counts" | No change: they already carry the tag, and the tag's written definition (docs/TAG-AUDIT-PROMPT.md) already says so. Round 3's question 1 is closed |
| Per-movie deep check, files 03 to 17 | "Pause it (recommended)" | Paused. The pilot and files 01 and 02 stay as they are |
| The small follow-up PR (doubled period, cost rows) | "Yes, open and merge it" | Already merged as PR 43 |
| Alert when a refresh never starts, and a six-month cap on R6 | "Yes to both" | Both built in this PR (below) |

**Claude's recommendations, now applied.** Each source was opened again on Dec 11 before applying.

| Id | Movie | Recommendation | Done |
|---|---|---|---|
| C-032 | One Starry Christmas (2014) | TV-G in place of G: it is a TV movie, and Rotten Tomatoes gives TV-G | Pinned in `facts` |
| C-077 | All I Want for Christmas (2013) | TV-14 in place of PG (Rotten Tomatoes) | Pinned in `facts` |
| C-078 | Christmas with the Andersons (2016) | TV-PG in place of PG (Rotten Tomatoes) | Pinned in `facts` |
| C-098 | 31 Minutes: One Hot Christmas, Making Of | Exclude: a making-of featurette, not a movie | Excluded, with its reason |
| C-018, C-028, C-053 | Silent Night, Lonely Night; Thank God: Christmas at Keller Ranch; Tony, Shelly and the Magic Light | Keep: each is set at Christmas, and an empty "marginal" tier is not worth a rule yet | No change |
| C-080, C-081 | Season of Love (2019) | Hold: a one-week limited run on Wikipedia's word alone would add the Theaters filter | No change |
| C-046 | Bratz Babyz Save Christmas | Leave: two Wikipedia pages still disagree | No change |

The dataset was updated offline with `python -m npp score` (it re-applies `curation.json`, no network). It changed
exactly four movies: the three ratings and the making-of, now unpublished. That file went to the private repo and
the lock pins it, so the site shows the change as soon as this PR merges, not at the next refresh.

**R6's six-month cap.** A wide cinema date now replaces an earlier limited run only if it comes at most 183 days
later (`catalog.WIDE_GAP_DAYS`). The old guard was "the same or the next year", which let the unpublished 1966 film
move 417 days. It's a Wonderful Life (18 days) and every published case from the Dec 11 refresh (median 14 days)
are well inside it.

**The alert for a refresh that does not start (F-14).** Two layers:
1. Independent of GitHub, already in place: the Refresh data workflow pings Healthchecks after every run, and the
   "North Pole Picks: morning refresh" check (1 day, 3 hours' grace) posts to #health when no ping arrives. That
   fires even if GitHub runs nothing at all.
2. New here: when the backup trigger (`tools/refresh_nudge.py`) has to start the refresh itself, or cannot check,
   the airings workflow posts a "Refresh backup" card to #alerts (and #run-logs) saying how many hours it has been.
   When the refresh started on its own, it stays quiet.

## Still open

| What | Who |
|---|---|
| Letters From Christmas Past: still waiting for a TMDB entry (airs Dec 13) | The refresh, each run |
| Licensed files in git history: decided ("remove it"), needs a day and Brent's go (plan above) | Brent, then one session |
| R14 (evidence above) | Brent |
| One conflict: C-046 Bratz Babyz Save Christmas (two Wikipedia dates) | Waits for a better source |
| Coverage rules R11 and R12 | After Christmas |
