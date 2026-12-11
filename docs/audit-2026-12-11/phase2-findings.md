# Phase 2: bulk checks by script (Dec 11, 2026)

Everything here was checked by script against the pinned data (public `168b0cb`, data `e7562b7`), the run log,
the git history of both repos and the GitHub Actions API. No AI research was used.

- Script: `python tools/audit/phase2_checks.py --data-repo ../north-pole-picks-data --dist dist`
- Full results with TMDB ids: `phase2-checks.json`
- All evidence was read on Dec 11, 2026.

## Summary

| # | Finding | Severity | Affected |
|---|---|---|---:|
| F-01 | Licensed data is still public in the repo's git history and in 6 Actions artifacts | High | whole dataset |
| F-02 | The scheduled daily refresh has never fired on the new repo | High | every day since Dec 8 |
| F-03 | A refresh that only re-used cached data is published as a new refresh | Medium | 3 of the last 4 runs |
| F-04 | "Just added and just left streaming" is 95% live-TV churn (fubo, Philo) | Medium | 82 of 86 events |
| F-05 | How a movie premiered contradicts its first-release type | Medium | 298 movies |
| F-06 | Junk or non-standard network names in "premiered on" | Medium | about 135 values, 20 of them junk |
| F-07 | Content advisories are empty for every movie | Low | 3,529 movies |
| F-08 | Co-directors change order (and sometimes names) on every live fetch | Low | about 60 movies per refresh |
| F-09 | Year and premiere disagree | Low | 3 movies |
| F-10 | Possible duplicate entries | Low | 2 pairs |
| F-11 | Movies with no tags or no kind tag | Low | 2 and 80 |
| F-12 | Leaving-soon dates are cut off on every run | Low | every run since Dec 6 |
| F-13 | Dead curation entries | Info | 12 entries |
| F-14 | Monitoring gaps | Medium | 7 gaps |

**Good news.** No duplicate ids, no values out of range, no tag contradictions the tag rules forbid (22 checks came back
with zero). **No hand-made correction has been lost to a refresh:** all 228 facts, 1,132 tag overrides, 62 Secretly
Christmas picks, 232 hand-featured movies and 39 excludes are reflected in the pinned data, and the data snapshots
from Dec 8 to Dec 11 show no curated value reverting. The built site holds exactly the 3,214 published movies.

## Findings

### F-01 Licensed data is still public (High)

- **Evidence.** (a) `git log origin/main -- data/movies.json` lists 8 commits from Dec 8 and 9 (`a52a61d` to
  `bbae77a`). `git show bbae77a:data/movies.json` returns the full 8.9 MB dataset. `changes.json` and `leaving.json`
  are in the same commits. (b) The Actions API lists 6 `fetched-data` artifacts created Dec 9 (about 1.5 MB each,
  holding `data/movies.json`), not expired. They expire by themselves on Dec 16.
- **Root cause.** PR #19 (Dec 9) removed the files from the current tree and stopped the artifact upload. It did not
  rewrite history or delete the artifacts already uploaded.
- **Affected.** The whole licensed dataset as of Dec 9.
- **Proposed correction.** Delete the 6 artifacts now (one API call each). For the history there are two options:
  rewrite `main` to drop the files from those commits (a force-push; open PR #33 would need re-basing), or accept
  the Dec 8-9 snapshots staying public. This is Brent's call; nothing has been changed.
- **Confidence.** High.
- **Stop it recurring.** `tests/test_licensed_data.py` already fails if a licensed file is tracked. Add a test that
  no workflow uploads a `data/` licensed file as an artifact.

### F-02 The scheduled daily refresh has never fired on the new repo (High)

- **Evidence.** Actions API, `event=schedule`: one run since the repo was re-created on Dec 8, a "Refresh TV airings"
  run at 03:49 UTC on Dec 11 (its 18:47 UTC slot, about 9 hours late). "Refresh data" has 13 runs and all are manual
  (`workflow_dispatch`): 8 succeeded, 4 failed, 1 was cancelled.
- **Root cause.** Not confirmed. The cron lines are valid and on the default branch. GitHub delays or drops scheduled
  runs, and this is common on newly created repos. The existing task "Get scheduled runs firing" covers it.
- **Affected.** Every day since Dec 8. The data is only fresh when a person or an AI session starts the workflow.
- **Proposed correction.** Add a second trigger that does not depend on GitHub's scheduler (a scheduled job that
  calls the workflow's dispatch API each morning), and keep the cron as a backup.
- **Re-checked 15:01 UTC, Dec 11.** The "Refresh data" slot at 09:23 UTC passed with no run; its last 8 runs are
  all manual. "Refresh TV airings" has now run on schedule twice (03:49 and 09:27 UTC); its slots are 10:41 and
  18:47 UTC, so each run started at least 9 hours after its slot, one at least 14 hours. So GitHub is running this
  repo's schedules, but many hours late, and the refresh's has not come at all.
- **Confidence.** High on the evidence, low on the cause.
- **Stop it recurring.** Set the Healthchecks check to expect a ping every 24 hours, so a refresh that never starts
  raises the alarm. Today the ping only happens when a run starts, so a missing run is silent unless that period is set.

### F-03 A cache-only run is published as a new refresh (Medium)

- **Evidence.** `data/runs.jsonl`: 15 of 32 runs made 0 TMDB requests. The last live fetch was Dec 10 at 14:50 UTC.
  The three runs after it (Dec 10 14:51, Dec 10 22:51, Dec 11 00:11) re-used it, and the last one is committed as
  "data: refresh 2026-12-11". The data snapshots confirm it: no where-to-watch value changed in those three.
- **Root cause.** TMDB answers are cached for 20 hours on purpose. Nothing in the data or the run log says how old
  the where-to-watch answers are, and the commit message uses the run date.
- **Affected.** 3 of the last 4 published runs. A visitor sees an "updated" date newer than the streaming data.
- **Proposed correction.** Record when each movie's where-to-watch was last fetched (Phase 5), and add
  `"fetched": "live" | "cache"` to the run log line.
- **Confidence.** High.
- **Stop it recurring.** A test that a run-log line with 0 TMDB requests cannot say `fetched: live`, and the Discord
  card showing the age of the oldest where-to-watch answer.

### F-04 The streaming-changes list is mostly live-TV churn (Medium)

- **Evidence.** `data/changes.json`: 86 events on Dec 10. 57 are fubo (29 left, 28 added) and 25 are Philo (13 added,
  12 left), across 77 movies. Only 4 are on a streaming service (Netflix, Prime Video, Paramount+, HBO Max). The
  built `/new/` page lists them under "Just added and just left streaming".
- **Root cause.** PR #22 added fubo and Philo as one-tap services. `npp/changes.py` tracks every one-tap service.
  Live-TV bundles carry a movie only while a channel has it on demand, so they churn daily.
- **Affected.** 82 of 86 events (95%).
- **Proposed correction.** A code rule: leave live-TV bundles (fubo, Philo) out of the changes list. Ask Brent first.
- **Confidence.** High on the numbers, medium on whether Brent wants them hidden.
- **Stop it recurring.** A test that `changes.diff` ignores live-TV services.
- **Also noted.** Events from Dec 5 and 6 (109 of them) are missing from `changes.json`. That is the test bug fixed
  on Dec 7, which wiped the file. They cannot be recovered.

### F-05 How a movie premiered contradicts its first-release type (Medium)

- **Evidence.** 256 published movies have `premiere.how = theaters` while `release` is not theatrical (201 unknown,
  53 tv, 2 video). 42 more have `premiere.how = streaming` while `release = tv`. Top-ranked examples: Home Alone 4
  (rank 48), Ice Age: A Mammoth Christmas (95), Kung Fu Panda Holiday (163), Stick Man (223), Mr. 365 (229).
  The Phase 1 sample found 3 of its 14 premiere errors this way.
- **Root cause.** `release` is corrected by rules and by hand (TV Movie genre, origin tags, a `-theatrical` override,
  the 30-vote rule). `premiere.how` keeps TMDB's raw release type. Two fields answer the same question and only one
  gets the corrections.
- **Affected.** 298 movies (9% of published).
- **Proposed correction.** A code rule: when `release` is known, `premiere.how` follows it (tv, streaming or video),
  and when `release` is unknown a "theaters" premiere is not shown as "in theaters". Ask Brent first.
- **Confidence.** High that the fields disagree. Which one is right varies by movie; the sample says `release` is
  right far more often.
- **Stop it recurring.** A test that no published movie has the two fields disagreeing (`phase2_checks.py` has it).

### F-06 Junk or non-standard network names (Medium)

- **Evidence.** 1,352 published movies name where they premiered. 135 use a name outside the standard list. About
  20 are not networks at all and show on the site as "premiered on ...": "TV-Y rating" (Yes, Virginia),
  "Earliest Known Date", "Fan Edit", "Original Cut", "LA Times", "Rental/purchase", "Internet", "Streaming",
  "Live Stream", "New York Indie Film Fest", "Echo Bridge", "Lionsgate", "Cinemark". The rest are spelling variants:
  PAX three ways, "ION Television" 7 times beside "ION", "Hallmark Movies  & Mysteries" with two spaces,
  "GAF" and "Great American Channel", "TVone Channel" and "TV One".
- **Root cause.** `catalog.clean_network` blocks known junk words and passes everything else that is short. Names
  pinned by a curation fact skip the cleaner.
- **Affected.** About 135 values; 15 more movies where the premiere network disagrees with the Wikidata broadcaster.
- **Proposed correction.** Extend the name table for the variants, and pin the junk ones by fact after checking a
  source. Both lists are in `phase2-checks.json`.
- **Confidence.** High.
- **Stop it recurring.** Count names outside the standard list in the run log and warn when the count rises.

### F-07 Content advisories are empty for every movie (Low)

- **Evidence.** 0 of 3,529 movies have a value in `advisories`. The README documents the field, the movie page has
  a line for it and two tests cover it.
- **Root cause.** Not confirmed (it needs one live TMDB answer, and the network was blocked). TMDB's `descriptors`
  list is likely empty for US releases.
- **Proposed correction.** Check one live answer. If TMDB has none for the US, say so in the README.
- **Confidence.** High that it is empty, low on why.
- **Stop it recurring.** A fill-rate line per field in the run log, so a field that drops to zero is seen.

### F-08 Co-directors change order on every live fetch (Low)

- **Evidence.** Between the Dec 9 and Dec 10 snapshots, 62 movies changed `director`; 55 of them hold the same names
  in a new order. Movies with more than three directors swap names (Billy and Mandy Save Christmas).
- **Root cause.** `catalog._directors` keeps TMDB's crew order, which is not stable, then cuts to three.
- **Proposed correction.** A code rule: sort by TMDB's credit id before cutting. Ask Brent first.
- **Confidence.** High.
- **Stop it recurring.** A unit test with shuffled crew.

### F-09 Year and premiere disagree (Low)

- **Evidence.** Merry Missed Connection (rank 281): year 2026, premiered on Lifetime Dec 6, 2025. Greyson Family
  Christmas: year 2021, premiere 2019. Holiday Hold-Up: year 2025, premiere 2024.
- **Root cause.** TMDB's primary release date is later than its own US TV date.
- **Proposed correction.** Pin the year by fact after checking a source (Phase 4 list).
- **Stop it recurring.** A drift-tolerant test: no premiere before the movie's year.

### F-10 Possible duplicate entries (Low)

- **Evidence.** Red Christmas (2016): TMDB 399372 and 1402949. Home for the Holidays (2017): 555303 and 1235177.
  The second of each has no IMDb id and is ranked past 3,000. Silent Night (2012) is two different films.
- **Proposed correction.** Check each pair by hand; exclude the second if it is the same film.

### F-11 Movies with no tags or no kind tag (Low)

- **Evidence.** 2 published movies have no tags (365 Days of Christmas, 1991; Christmas at the Campground, 2026).
  80 have no kind tag. 3 single contradictions: royal without romance, horror with thriller, date-night on a TV movie.
- **Root cause.** Kind tags come from TMDB genres. A movie with no genres gets none.
- **Proposed correction.** Hand-tag the 5. The 80 are a research gap.

### F-12 Leaving-soon dates are cut off (Low)

- **Evidence.** Every run since Dec 6 logs "stopped at 16 pages; later dates not checked this run" (17 runs).
- **Root cause.** The free plan of the Streaming Availability API allows 1,000 requests a month.
- **Proposed correction.** None needed if the nearest dates are the ones read first. Worth one line on the page.

### F-13 Dead curation entries (Info)

12 entries in `approved`, `secretly_christmas` and `vibes` point at movies that are also excluded, so they do
nothing. Safe to leave or remove.

### F-14 Monitoring gaps (Medium)

1. Nothing alerts when a scheduled run does not start (F-02).
2. The run log does not say whether a run was live or from cache (F-03).
3. Nobody compares the live site with the data after a deploy. Not checked here either: the network was blocked.
4. Nobody checks that watch links still open. Not checked here either, for the same reason.
5. No fill-rate line per field, so a field can empty out unseen (F-07).
6. The daily tag check last logged on Dec 8. 13 movies were added on Dec 10.
7. Research facts cover 2,387 movies as of Dec 6. Movies added since have none, and nothing lists them.

## Empty fields a script can fill

| Field | Empty (published) | Script fill available now | Needs the network |
|---|---:|---|---|
| Network on a TV premiere | 432 | 37 from the Wikidata broadcaster we already hold | Wikidata match by TMDB id for movies with no IMDb id |
| Certification | 1,938 | none | Wikidata's MPA rating property (CC0) |
| Premiere | 675 | none | research |
| Where to watch | 932 | none | Phase 3 measures whether these are real |
| Poster | 69 | none | TMDB has none |
| IMDb id | 247 | none | Wikidata by TMDB id |

The 37 network fills are listed in `phase2-checks.json`. They are a display rule (show the broadcaster when the
premiere names none), so they wait for Brent's OK with the other code rules.

## Still to check when the network allows it

- Live site JSON against the repo's data.
- Watch links (each movie's TMDB watch page) for dead links.
- One live TMDB answer for the advisories question.
