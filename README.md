# 🎄 North Pole Picks

**Every Christmas movie, one score, and where to watch it.**
Live at **[northpolepicks.com](https://northpolepicks.com)**.

Rotten Tomatoes, IMDb, Metacritic and TMDB each tell part of the story, and every one of them
is cluttered with things that aren't Christmas movies. North Pole Picks pulls them together for
just this one genre: a single, explainable **Picks Score**, plus where each movie is streaming in
the US right now.

## How it works

```mermaid
flowchart LR
  subgraph "GitHub Actions · daily in December"
    A[TMDB<br/>discover by keyword] --> B[TMDB details<br/>posters · providers · trailers]
    B --> C[Wikidata<br/>RT · Metacritic]
    C --> D[score.py<br/>Picks Score]
    D --> E[(data/movies.json)]
  end
  E -- git push --> F[Netlify build<br/>python -m npp build]
  F --> G[Static site<br/>1 page per movie]
```

- **The dataset is the database, kept private.** `data/movies.json` is a sorted, pretty-printed JSON file, so
  every refresh is a reviewable git diff ("Elf left Max, arrived on Hulu"). It's built from TMDB, JustWatch and
  Streaming Availability data, whose terms allow showing it on the site but not republishing it, so it and the
  other licensed files live in a private repo. `data/licensed.lock` pins the exact version each commit uses, and
  `python tools/licensed_data.py pull` copies it into `data/` (the code, rules and run logs here are public).
- **Fetching and building are separate.** Only the scheduled GitHub Action talks to the APIs.
  Netlify builds from the pinned data with no API calls, so a deploy can't be broken by an API outage.
- **Cached and polite.** Raw API responses are cached (never including API keys) and reused
  within a day, so a re-run only pays for what changed. IMDb's ratings file is downloaded once a run, but only while IMDb is switched on (it's off until IMDb grants permission).
- **Licensed sources only.** Every rating carries a `via` tag saying where it came from, and
  `catalog.LICENSED_RATINGS` lists the only sources allowed into the score (see "Data and licenses").
- **Zero dependencies.** The pipeline is standard-library Python 3.11. The site is plain HTML,
  one stylesheet and about 60 lines of JavaScript. Every page works with JavaScript off.

## The Picks Score

One number for "how good is this to watch at Christmas?" ([`npp/score.py`](npp/score.py), explained
for readers at [/about](https://northpolepicks.com/about/)):

| Part | Weight | From |
|---|---|---|
| **Audience** | 40% | TMDB (IMDb at 65% joins it if IMDb grants permission), Bayesian-shrunk toward the catalog average: `adjusted = v/(v+m)·R + m/(v+m)·C`, so a 40-vote TV movie at 8.9 can't outrank *Home Alone* |
| **Crowd** | 40% | how many people rated it, log-scaled: 1,000 ratings = 0, 1,000,000+ = 100. Christmas movies are rewatched every year, and that is the signal critics miss |
| **Critics** | 20% | Rotten Tomatoes (55%) + Metacritic (45%), from Wikidata. Shown on its own only when both have scored the movie (one outlet alone would just be its number under another name) |
| **Buzz** | bonus, up to +10 | how many of the 23 editorial "best Christmas movies" lists in [`data/lists.json`](data/lists.json) name it, on a √ curve (all = +10, a quarter = +5, one = +2). Only ever adds, so unranked TV movies keep their score |

Missing parts drop out and the rest renormalise; movies with no critics score are flagged
`audience_only`. Each score carries a **confidence** level (high / medium / low).

**How the weights were chosen.** A plain critics-plus-audience blend ranked *Elf* #34 and
*Christmas Vacation* #54. The weights were tuned against a benchmark
([`tests/test_benchmark.py`](tests/test_benchmark.py)): ten crowd favorites should land in the top 30,
eight classics in the top 20, and the duds at the bottom. At 40/40/20, 9 of 10 favorites make the
top 25 and every classic stays in the top 18. The benchmark runs in CI and after every data refresh.

## Theaters and streaming changes

- **How it premiered.** TMDB's release types are often wrong for TV movies, so the premiere line follows our
  corrected release tag (`tags.align_premiere`, Dec 11, 2026): a TV special TMDB files under cinemas says TV.
  TMDB's own answer is kept as `tmdb_how`. When TMDB lists a premiere night or a limited run before the wide
  cinema release, the premiere is the wide date and the earlier one is kept as `limited` (`catalog._premiere`).
  A premiere pinned in `curation.json` "facts" always wins.
- **Two debuts.** Some TV movies stream a few days before they air (Great American Pure Flix, then Great
  American Family), or air first and stream the next day (Hallmark Channel, then Hallmark+). The first US date is
  the premiere; the second is `premiere.then` (`date`, `how`, `where`) and shows as a second line on the movie
  page. It is hand-entered in `curation.json` "facts" from the network's own page, never guessed
  (`tools/audit/streaming_first.py` reads Great American's lineup page).
- **In theaters.** A movie whose US premiere is theatrical (TMDB release type 2/3) shows *In theaters now*
  for up to 75 days, until its US digital release (type 4) or until any US service streams, rents or sells it.
  `/new/` has no-JavaScript filter chips (Theaters / TV / Streaming) built from radio buttons and CSS `:has()`.
- **Just added / just left.** Each refresh compares where every movie streams with the last dataset
  ([`npp/changes.py`](npp/changes.py)) and records arrivals and departures on the big services in
  `data/changes.json` (kept 60 days, shown for 21). These are changes we observed, not advance
  "leaving soon" dates, which only licensed sources have. A suspiciously large batch (over 25% of the
  catalog at once) is treated as a data glitch, dropped, and noted in the run log. TMDB responses are
  cached for 20 hours, so where-to-watch is re-checked every run.

## Run it locally

```bash
python -m unittest discover -s tests -t .   # unit tests, no network
python -m npp build                          # render dist/ from data/movies.json
python -m http.server -d dist                # open http://localhost:8000

# refresh the data (needs a free TMDB key; IMDb's dataset and Wikidata need no key)
export TMDB_TOKEN=...
python -m npp fetch
```

## Analytics

Cookie-free and only on the live domain: Cloudflare Web Analytics counts visits, Umami counts taps
(searches, filters, movie opens, trailer and where-to-watch clicks via `data-track` attributes). No
cookie banner needed, nothing personal collected. IDs live in [`site.json`](site.json); empty means off.
Visiting `/me` on a device stops counting it, so the owner's own browsing doesn't skew the numbers.

## Run log

Every scheduled refresh appends one line to [`data/runs.jsonl`](data/runs.jsonl), even when nothing
changed or the run failed: status (`ok` / `partial` / `failed`), how many movies were added, removed or
changed (score or where-to-watch), how many have IMDb ratings, whether IMDb's dataset and Wikidata
answered (`imdb`, `wikidata`: `ok` or `failed: why`), how many saved ratings from a source we no longer
use were dropped (`unlicensed_dropped`), and live API requests. It's the project's honest operating history.

**If the schedule doesn't fire.** GitHub's schedule for the refresh never fired after the repo was re-created on
Dec 8, 2026. As a backup, each **Refresh TV airings** run ends by checking when the data refresh last started and
starts one if none has in 20 hours (8 days outside December): [`tools/refresh_nudge.py`](tools/refresh_nudge.py).
A failed run doesn't count as a start. It is a backup inside GitHub, not an independent trigger.

## What counts as a Christmas movie

[`data/curation.json`](data/curation.json) holds the rules: the TMDB keywords that qualify a movie,
minimum votes and runtime, hand-picked includes and excludes, and extra tags. `secretly_christmas`
lists movies that are *set* at Christmas but aren't *about* it (Die Hard, Carol, Eyes Wide Shut): they
stay in the dataset but get their own "Secretly Christmas" section instead of the main ranking. `launch_limit`
publishes the N best-known movies (`secretly_launch_limit` for that section); set them to `null`
to publish everything.

**Best-of lists as a coverage check.** TMDB keywords miss Christmas movies nobody tagged. Every title in
[`data/lists.json`](data/lists.json) that the keywords didn't find is looked up on TMDB by title and year and
added (minimum runtime still applies, so cartoon shorts stay out). A listed movie whose plot summary never
mentions Christmas goes to Secretly Christmas instead of staying unpublished. Titles still unmatched are
named in the run log (`missing_titles`). Only titles and years are stored, never a list's text or order.

**This season's premieres.** TMDB adds keywords to a new TV movie days or weeks after its entry appears,
so the keyword search can't see this week's Hallmark or Lifetime premiere. Each refresh also searches TMDB
titles for Christmas words ("christmas", "mistletoe", "merry"…) among last year's, this year's and next
year's releases, and looks up the TV schedule's unmatched titles (`data/airings_runs.jsonl`) by exact
title. A hit still needs a Christmas word in its title or plot summary. TMDB leaves runtime empty until a
movie airs, so an empty runtime is accepted for this year's and next year's releases only. The run log
counts them (`new_releases_added`).

**Hand-picked by title (Dec 11, 2026).** A premiere that is on a network's own schedule but not in the catalog
can be named in `curation.json` under `include_titles` (title, year, an optional second title, a source and a
reason) when its TMDB id isn't known. Each refresh looks the title up on TMDB by exact title and year and treats
a match like a hand-picked include. Titles TMDB doesn't have yet are listed in the run log
(`picked_titles_waiting`) and tried again on the next refresh.

## More like this and drinking games

Every movie page ends with **More like this**: six similar movies picked at build time, no API calls
([`npp/similar.py`](npp/similar.py)). Shared TMDB keywords count most, weighted by how rare they are, so
sharing "nutcracker" matters and sharing "christmas" doesn't; vibes, genres, the same director and the same
series add to it, and the result is multiplied by the Picks Score so the suggestions are worth clicking.
Family movies never suggest horror, and the main list never suggests "Secretly Christmas" picks.

Some favorites also get a **drinking game**: original rules written for this site in
[`data/drinking_games.json`](data/drinking_games.json), shown on the movie page and collected at
[/drinking-games](https://northpolepicks.com/drinking-games/). A test checks every game points at a real movie.

## The dataset

One record per movie in `data/movies.json`:

| Field | Example | Notes |
|---|---|---|
| `id` | `elf-2003` | URL slug: `/movie/elf-2003/` |
| `tmdb_id`, `imdb_id` | `10719`, `tt0319343` | |
| `title`, `year`, `runtime`, `certification` | `Elf`, `2003`, `97`, `PG` | |
| `overview`, `tagline`, `director`, `genres` | | |
| `vibes` | `["comedy","family","kids","santa"]` | categories: kind, origin, mood, audience, story (`npp/tags.py`, hand fixes in `curation.json`) |
| `advisories` | `["Language","Some Violence"]` | why it got its US rating (TMDB release descriptors); shown on the movie page |
| `studios` | `["Crown Media Productions"]` | production companies (TMDB); tells a Hallmark Channel original from a Hallmark Entertainment TNT film |
| `broadcaster` | `["Hallmark Channel"]` | original network (Wikidata P449), for the Hallmark / Lifetime / Great American Family shelves |
| `release` | `theatrical` | how it first reached US viewers: `theatrical`, `tv`, `streaming` (digital, incl. direct-to-digital), `video` (disc only), or `null` when we can't tell; drives the "Theatrical releases" shelf (`tags.release_type`) |
| `poster`, `backdrop`, `trailer` | `/abc.jpg`, YouTube key | TMDB image paths |
| `ratings` | `{"imdb":{"value":7.1,"votes":349805},"rt":{"value":86,"via":"wikidata"}}` | raw, per source; `via` marks a second source |
| `score` | `{"picks":77,"audience":69,"critics":77,"crowd":85,"confidence":"high","audience_only":false}` | computed |
| `lists` | `["empire","variety",…]` | ids of the best-of lists naming it (absent if none); `score.buzz` = `{"lists":21,"of":23,"bonus":9.6}` |
| `providers` | `{"flatrate":[…],"rent":[…],"buy":[…],"link":…}` | US, from JustWatch via TMDB |
| `popularity`, `featured` | | `featured` = in the launch set |
| `premiere` | `{"date":"2026-11-14","how":"tv","where":"Hallmark Channel"}` | US debut from TMDB release dates (`tv` / `streaming` / `theaters`); `null` if TMDB has no dated US release |
| `lang` | `en` | original language; release lists skip foreign movies with no US release or availability |

## New releases

`/new/` lists the current Christmas season: **Coming up** (soonest first) and **Out now** (newest first),
each card showing its US premiere date and network. `/new/<year>/` keeps the last five seasons, best first.
Nothing is hard-coded to a year ([`npp/seasons.py`](npp/seasons.py)): the season flips every July 1, "today" is
US Eastern time, and the archive window rolls forward on its own.

Two labels, one rule each, on every card (server-rendered and `site/app.js`) and the movie page (Dec 8, 2026):
- **New** (red corner tag): the movie's US premiere is in the current season (`seasons.is_new`). Nothing else.
- **Not scored yet** (under the title): no Picks Score, because our licensed sources don't have enough ratings
  (`seasons.unscored`). An older movie can be unscored; it is never called New. Before Dec 8 one "New" tag meant
  both, so 2021 movies with few ratings were tagged New on `/new/2021/`.

A third label is for the score itself (Dec 11, 2026). **Not enough ratings yet** replaces the Picks Score number on
the movie page, in the matcher and on TV listings when the score rests on fewer than 25 TMDB votes and no critics
score (`seasons.few_ratings`, `score.SHOW_MIN_VOTES`). Such a score is mostly the catalog average, so it said
about 30 for every one of them. The stored score and the ranking don't change.

**Finding them.** TMDB keywords a new TV movie days or weeks late, so each refresh also searches titles for
Christmas words (`pipeline.NEW_RELEASE_WORDS`). A hit still needs a Christmas word in its title or summary, and
since Dec 8, 2026 it also needs *one* thing that vouches for it (`pipeline.vouched_for`): an IMDb id, any TMDB
votes, US where-to-watch, a named network, a production company, its title on the US TV schedule, or a past
hand review. A hit with none of those (yule logs, amateur uploads) is **held**: kept in `data/movies.json` with
`"held": true`, off the site, and named in the run log's warnings. To publish a held movie, add it to
`curation.json` "feature". The flag is re-checked on every refresh, so a held premiere goes live by itself once
TMDB adds an IMDb id, votes or a network.

## Discovery first (Dec 7, 2026)
The home page opens on **Most popular**: TMDB popularity (what's trending now) blended with TMDB vote count
(how well known it is), both on a log scale (`site.mark_tiers`). The Picks Score is one of the sort options,
orders the best-of list pages and the Matchmaker, and is explained on each movie page below the watch options.
Cards show the one rating the site may display (`PUBLIC_RATINGS`, TMDB today) once it has 25+ votes, plus a
small 🎄 for the best-scored 2% (**Top pick**, by rank rather than a fixed number). Movie pages list each list
page the movie ranks on, but no overall "#x of all" rank.

## Ranked list pages (SEO)

Every streaming service and every vibe also gets its own static, crawlable page: `/streaming/netflix/`,
`/streaming/free/`, `/best/hallmark/`, `/best/netflix-original/`, `/best/comedy/` and so on, top 100 by Picks Score,
with `ItemList` + `BreadcrumbList` structured data. Searches like "christmas movies on netflix" land on a real page
instead of a filtered query string. Movie pages carry `Movie` schema with director, genre, runtime, rating and an
IMDb `sameAs` link, plus breadcrumbs.

Each list page also has a compact search bar (`layout.finder`, driven by `site/app.js`, the same script as the home
page): search inside the list, sort it, and narrow it by streaming service and mood, or on a `/streaming/` page by
Type, Mood and Story. Only pills that narrow the list are offered: at least 3 movies and under 90% of it ("Cozy" isn't
offered on `/best/hallmark/`, where it fits 494 of 496), and a dropdown with fewer than 2 pills left is dropped. It filters the whole list, not just the 100 cards in the HTML: app.js reads `/movies.json` plus the page's
own `order.json` (its movie ids, best first), so "Ranked" keeps the page's order. With JavaScript off the bar is hidden
and the page is the plain ranked list.

Categories come from `npp/tags.py`: kind (TMDB genres, so Thriller is no longer Action and TMDB's "Music" is no longer
"Musical"), origin (the US premiere network and Wikidata's original broadcaster beat the production company), mood,
audience and story tags from TMDB keywords, rating and plot summary. Re-derive offline with `python -m npp score`;
fix single movies in `curation.json` under `vibes` ("musical" adds, "-kids" removes). See
`docs/CATEGORY-AUDIT-2026-12-06.md`. Search also matches original titles
(東京ゴッドファーザーズ) and the hand-written `aliases` in `curation.json`.

## Project layout

```
npp/
  http.py       cached JSON client with retries and rate limiting
  sources.py    TMDB client, IMDb dataset reader, Wikidata queries
  catalog.py    raw API responses → clean records; load/save the dataset
  score.py      the Picks Score
  seasons.py    new releases by season: upcoming vs out now, rolling yearly archive
  similar.py    "More like this" on every movie page (keywords, vibes, director, franchise × quality)
  pipeline.py   discover → enrich → score → save
  site.py       static site generator: build() writes every page into dist/
  layout.py     shared page parts: page shell, nav, posters, cards, ratings, where-to-watch helpers
  home.py       the home page and browse grid
  movie_page.py one page per movie
  list_pages.py ranked list pages (/best/…, decades, /streaming/…)
  new_pages.py  /new/ and past seasons, with streaming moves
  az.py         the A–Z index (/movies/)
  places.py     "set in" pages (/set-in/…)
  info_pages.py /about/, /drinking-games/, /removed/, 404
site/           stylesheet, script and static files copied into dist/
data/           curation.json (the rules), lists.json (best-of lists), drinking_games.json (hand-written games), licensed.lock (pins the private dataset: movies.json etc.)
tests/          unit tests with fixtures
```

## Data and licenses

| Source | What we take | Terms |
|---|---|---|
| [TMDB API](https://www.themoviedb.org/api-terms-of-use) | catalog, details, directors, posters, TMDB rating, where-to-watch (JustWatch) | non-commercial key; credit + "not endorsed" line |
| [IMDb non-commercial datasets](https://developer.imdb.com/non-commercial-datasets/) | **Off for now.** `title.ratings.tsv.gz` (rating + vote count, inside the Picks Score only) once IMDb grants permission | personal and non-commercial use only, so Brent asked IMDb for permission in Dec 2026. To switch it on, add `catalog.IMDB_LICENSED` back into `catalog.LICENSED_RATINGS`; the credit line "Information courtesy of IMDb (https://www.imdb.com). Used with permission." then appears by itself. |
| [Wikidata](https://www.wikidata.org) | Rotten Tomatoes and Metacritic review-score statements, original broadcaster | CC0 |

Raw IMDb, Rotten Tomatoes and Metacritic numbers are never published (`site.PUBLIC_RATINGS`); the public
`/movies.json` holds only the Picks Score. OMDb was removed in Dec 2026 (its terms don't allow this use).

**Non-commercial.** The TMDB key is for non-commercial use. Before adding anything
that earns money (ads, affiliate links such as Amazon or streaming referral links, sponsorships, paid
features), get a commercial agreement with TMDB and a license from IMDb first, and check JustWatch's terms too.

## Credits

Built by **Brent Unkrich** ([@bunkrich](https://github.com/bunkrich)) with Claude. Sister site:
[Clubhouse Tonight](https://clubhousetonight.com).

Movie data and images from [TMDB](https://www.themoviedb.org). Streaming availability from
[JustWatch](https://www.justwatch.com). Critics scores via [Wikidata](https://www.wikidata.org) (CC0).
This product uses the TMDB API but is not endorsed or certified by TMDB.

## Run logs → Discord

Every routine run posts one card to `#run-logs` on the private **Brent HQ Alerts** Discord server (the data refresh and the TV airings refresh). A run that failed also posts to `#alerts`. Healthchecks.io stays the alarm for a run that never happens and posts to `#health` itself. The cards come from `.github/scripts/discord_notify.py` (the same file in every project repo, so every message looks the same). The webhook URLs live only in the GitHub Actions secrets `DISCORD_RUNLOGS_WEBHOOK` and `DISCORD_ALERTS_WEBHOOK`; a missing secret skips that channel and never fails a workflow.
