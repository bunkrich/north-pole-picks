# Phase 5: where each value came from (data model and logging proposal)

A proposal only. Nothing here is built. The aim is the smallest change that lets every value on the site answer
three questions: **where did it come from, when was it last checked, and how was it made** (api, rule, ai, human).

Pinned to public `168b0cb`, data `e7562b7`. Dec 11, 2026.

## Where we are today

| Kind of value | Count | Carries a source | Carries a date checked | Says how it was made |
|---|---:|---|---|---|
| Facts in `curation.json` "facts" | 228 | yes, all | only in the change log | no |
| Tag overrides in "vibes" | 1,132 on 861 movies | no (837 of 978 logged changes have none) | only in the change log | no |
| Rule-made tags | 12,170 | no | no | no, and not which rule |
| Premiere, rating, runtime, cast from TMDB | all movies | no | one date for the whole file | no |
| Where to watch | 2,282 movies | no | one date for the whole file | no |
| Research facts in `data/research/web.json` | 2,387 movies | yes, every item | one date for the whole file | no |

Two things already work and should stay as they are:

- **Facts are locked.** `apply_facts` runs after TMDB on every refresh, so a pinned value wins. Phase 2 checked all
  228 facts and 1,132 tag overrides against the data: none was lost.
- **The change log exists.** `data/curation-log.csv` has the date, PR, AI and reason for every curation change.

So the gap is not locking. It is that the data itself cannot say which values are pinned, which came from an API,
and when anything was last looked at.

## The proposal: four small additions

One vocabulary everywhere: `by` is one of `api`, `rule`, `ai`, `human`; `src` is a URL or a source name
(`tmdb`, `wikidata`, `plot`); `at` is the date last checked.

### 1. One check date per movie, and a note for every value that is not plain TMDB

In `movies.json` (private data, never shown as is), each movie gets:

```json
"fetched_at": "2026-12-10",
"prov": {
  "premiere": {"by": "human", "src": "https://www.prnewswire.com/...", "at": "2026-12-10"},
  "broadcaster": {"by": "api", "src": "wikidata", "at": "2026-12-11"}
}
```

- `fetched_at` is the day TMDB actually answered for this movie (the cache entry's date, not the run's date). It
  is the check date for every plain TMDB value **and for where-to-watch**. This is the per-movie check date for
  availability. Today a run that only reads the cache stamps the whole file as fresh (F-03).
- `prov` lists only the exceptions: a value set by a curated fact, by Wikidata, or by one of our rules where the
  rule changes what TMDB said (the corrected first-release type). No entry means "TMDB, on `fetched_at`".
- Cost: three lines at each place the pipeline already sets these values (`build_record`, the Wikidata fill,
  `apply_facts`). About 600 `prov` entries today, under 100 KB.

### 2. A source and date for tag overrides, without changing "vibes"

`vibes` stays `{id: ["tag", "-tag"]}`: tests, the daily tag check and three tools read it. Add a sibling map:

```json
"vibes_why": {
  "1104171": {"black-leads": {"by": "ai", "src": "https://...", "at": "2026-12-07", "who": "Claude"}}
}
```

- **New rule, enforced by a test:** an override added after the cut-over date must have a `vibes_why` entry.
  Identity and fact tags (`black-leads`, `latino-leads`, `hallmark`, `lifetime`, `gaf`, `netflix-original`,
  `theatrical`, `sequel`) need a URL. Story and mood tags may cite `"src": "plot"` (the plot summary is the source
  the tag definitions name) but still need a date and a who.
- **The 837 without a source:** a script fills `by`, `at` and `who` from the change log for all of them, and `src`
  for the 141 rows that have one. The rest get `"src": null` and are counted in the run log as "tag overrides
  without a source". The count can only go down. The daily tag check works them off from rank 1.
- `tools/curation_log.py` keeps writing the change log from the diff, and reads `vibes_why` for its source column.

### 3. Which rule made each rule-made tag

Each rule in `npp/tags.py` gets a short name where it fires, and `tags.assign` returns it alongside the tag:

```json
"vibes_by": {"small-town": "kw:small town", "romance": "genre:Romance", "cozy": "text:COZY_TEXT", "hallmark": "override"}
```

- Stored in `movies.json` for published movies only (about 12,000 short strings, roughly 250 KB).
- What it buys: an audit can join wrong tags to the rule that made them and report an error rate per rule; a rule
  change can report how many tags it adds and removes before it ships; the run log can count tags per rule so a
  silent jump is visible.
- Smaller option if file size matters: do not store it, and add `python -m npp why <tmdb id>` that recomputes the
  names on demand. Same information, no storage, but no per-rule counts in the run log.

### 4. A check date on each research item

Every item in `data/research/web.json` (facts, set_in, filmed_in, connections) and every `verified-*.json` item:

```json
{"text": "...", "source": "https://...", "at": "2026-12-06", "by": "ai", "checked_by": "second AI"}
```

- `at` is when the source was last opened and the item confirmed. Backfill: the file's research date (Dec 6) for
  all, and the second-check date for the items a second check passed.
- `checked_by` is empty until someone other than the author confirms it. The site may then choose to show only
  items with a second check for high-traffic movies. (The site already shows research items on movie pages; the
  second-check batches found 67% to 93% of entries fine as written.)

## Locking: what to add

Facts already lock `title`, `year`, `release_date`, `certification`, `premiere`, `release`, `home_premiere`.

1. **Fields that cannot be corrected today.** `broadcaster`, `runtime` and `director` have no slot in facts, so a
   wrong one can only be fixed on TMDB. Add those three to `FACT_FIELDS`. (Not cast, plot or poster: those should
   be fixed at TMDB, which is the licensed source.)
2. **Stale pins.** A pin stays for ever, even after TMDB fixes its value or changes it to something newer. Add two
   counts to the run log: "pins that now equal TMDB" (can be retired) and "TMDB changed under a pin" (worth a look).
   Neither blocks a refresh.
3. **Research items** live in the repo and the refresh never rewrites them, so they are locked by design. No change.

## Run log additions

One line per run already exists (`data/runs.jsonl`). Add:

| Field | Why |
|---|---|
| `fetched`: `"live"` or `"cache"` | A cache-only run must not look like a new refresh (F-03) |
| `oldest_fetched_at`, `movies_fetched_today` | Shows how stale the stalest movie is |
| `prov_counts`: values by `api / rule / ai / human` | Provenance coverage over time |
| `tag_overrides_without_source` | The backlog from section 2, must only fall |
| `tags_by_rule` (top changes since last run) | A rule that suddenly fires 200 more times is visible |
| `pins_equal_to_tmdb`, `tmdb_changed_under_pin` | Stale pins |

## What this does not do

- No database, no history per field. Git history of `curation.json` and the change log already give history.
- No change to what the site shows. A "checked on" date next to where-to-watch could come later from `fetched_at`.
- No new fields in the public repo beyond `curation.json` (`vibes_why`) and the research files. `prov`,
  `vibes_by` and `fetched_at` live in `movies.json`, which is private.

## Order of work

| Step | What | Size |
|---|---|---|
| 1 | `fetched_at` per movie, `fetched` in the run log | small; also fixes F-03 |
| 2 | `vibes_why`, the backfill script and the test | small |
| 3 | `prov` for facts and Wikidata values | small |
| 4 | `at` on research items (backfill by script) | small |
| 5 | Rule names and `vibes_by` | medium: touches every rule in `tags.py` |
| 6 | Three more fact fields and the stale-pin counts | small |

## Questions for Brent

1. Store which rule made each tag (about 250 KB in the private file), or compute it on demand?
2. For the 837 tag overrides with no source: is "the plot summary" an acceptable source for story and mood tags,
   with a URL required only for identity, network and release tags?
3. Should the movie page show "where to watch checked on <date>" once the per-movie date exists?
