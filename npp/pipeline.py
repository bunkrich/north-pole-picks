"""The data pipeline: discover → enrich → score → save.

    python -m npp fetch      pull everything from TMDB, IMDb's dataset and Wikidata into data/movies.json
    python -m npp score      re-score data/movies.json without any network calls
    python -m npp build      render the static site into dist/ (no network)

Raw API responses are cached in .cache/ (keyed without API keys), so a same-day re-run only pays
for what changed. Every rating is tagged with where it came from, and only licensed sources are kept
(catalog.LICENSED_RATINGS).
"""
from __future__ import annotations

import json
import re
import os
import sys
from datetime import date, datetime, timezone
from pathlib import Path

from . import catalog, lists, seasons, tags
from .http import Http, HttpError
from .score import score_all
from .sources import TMDB, IMDbRatings, Wikidata

ROOT = Path(__file__).resolve().parent.parent
DATA = ROOT / "data"
CATALOG = DATA / "movies.json"
CURATION = DATA / "curation.json"
CACHE = ROOT / ".cache"
RUNLOG = DATA / "runs.jsonl"
CHANGES = DATA / "changes.json"   # streaming arrivals/departures we observed (npp/changes.py)
LEAVING = DATA / "leaving.json"   # advance "leaving Netflix Dec 31" dates (npp/leaving.py)


def log(msg: str) -> None:
    print(msg, file=sys.stderr, flush=True)


def load_curation() -> dict:
    return json.loads(CURATION.read_text())


def notability(r: dict) -> int:
    """How well known a movie is. Drives the launch set."""
    rt = r.get("ratings", {})
    return max(rt.get("imdb", {}).get("votes", 0), rt.get("tmdb", {}).get("votes", 0) * 8)


# TMDB's "christmas" keyword is noisy (a single Christmas scene earns it), so the main list can require
# the movie to actually be about Christmas: a Christmas word in its title or plot summary.
# "Santa" but not a saint or a place: Santa Cecilia (the Rome orchestra), Santa Fe, Santa Maria, Santa Cruz, or
# Santana / Santander / Santano (and Noël Coward isn't Noël). Dec 8 2026: the new-release title search let ~20 of those onto the main list.
SANTA = (r"\bsanta(?!n)(?!\s+(?:fe|cecilia|maria|marta|cruz|monica|barbara|clara|rosa|ana|lucia|teresa|"
         r"catalina|cristina|águeda|agueda|eulalia|sofia|isabel|elena)\b)")
CHRISTMAS_WORDS = re.compile(
    r"christmas|x-?mas|" + SANTA + r"|\bno[eë]l(?!\s+coward)|\byule|\badvent\b|mistletoe|nativity|"
    r"scrooge|grinch|nutcracker|\bclaus\b|\bjingle|krampus", re.I)
# Winter words that aren't Christmas on their own ("a holiday romance" can be a summer vacation; Frozen has
# "sleigh-pulling reindeer"): they only count when the movie also has a Christmas-specific TMDB keyword.
WINTER_WORDS = re.compile(r"\bholidays?\b|\bsleigh|\breindeer|north pole|\belf\b|\belves\b", re.I)
CHRISTMAS_KEYWORD = re.compile(r"christmas|x-?mas|santa|nativity", re.I)


def mentions_christmas(r: dict) -> bool:
    text = f"{r.get('title') or ''}\n{r.get('overview') or ''}"
    if CHRISTMAS_WORDS.search(text):
        return True
    return bool(WINTER_WORDS.search(text)) and any(CHRISTMAS_KEYWORD.search(k) for k in r.get("keywords", []))


# New releases: TMDB adds keywords to a new TV movie days or weeks after its entry appears, so the keyword
# search misses this season's premieres (Dec 7 2026: Christmas in Canterbury, Mending Hearts for Christmas).
# A title search on these words for recent years finds them; a hit still needs a Christmas word in its title
# or plot summary (CHRISTMAS_WORDS), so "Merry" alone doesn't let in a summer comedy.
NEW_RELEASE_WORDS = ("christmas", "xmas", "santa", "claus", "mistletoe", "noel", "yule", "jingle", "merry",
                     "holiday", "nutcracker", "sleigh", "reindeer", "north pole", "tinsel", "eggnog", "carol")
AIRINGS_RUNLOG = DATA / "airings_runs.jsonl"


def new_release_hits(results, have: set[int], exclude: set[int]) -> dict[int, dict]:
    """TMDB search results → {id: result} for movies we don't have whose title or plot names Christmas."""
    out: dict[int, dict] = {}
    for m in results:
        tid = m.get("id")
        if not tid or tid in have or tid in exclude or m.get("adult"):
            continue
        if CHRISTMAS_WORDS.search(f"{m.get('title') or ''}\n{m.get('original_title') or ''}\n{m.get('overview') or ''}"):
            out[tid] = m
    return out


# Title-search hits with nothing behind them (Dec 8 2026: yule logs, amateur YouTube uploads, a school panto)
# are held back: kept in the dataset, off the site, and listed in the run log until something vouches for them.
# A brand-new Hallmark or Lifetime premiere often has no IMDb id and no votes yet, so any one signal is enough.
REVIEWED = DATA / "tags-reviewed.json"


def _norm_title(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", " ", (t or "").lower()).strip()


def aired_titles(airings_path: Path | None = None) -> set[str]:
    """Normalised titles on the US TV schedule: matched airings plus the latest run's unmatched ones."""
    titles = {_norm_title(t.split(" · ")[0]) for t in unmatched_airing_titles()}
    try:
        rows = json.loads((airings_path or DATA / "airings.json").read_text()).get("airings", [])
    except (OSError, ValueError):
        rows = []
    return titles | {_norm_title(a.get("title", "")) for a in rows}


def reviewed_ids(path: Path | None = None) -> set[int]:
    try:
        return set(json.loads((path or REVIEWED).read_text()).get("reviewed", []))
    except (OSError, ValueError):
        return set()


def vouched_for(r: dict, aired: set[str], reviewed: set[int]) -> bool:
    """Anything that says a title-search hit is a real, findable movie and not a stray upload."""
    prov = r.get("providers") or {}
    return bool(r.get("imdb_id")
                or ((r.get("ratings") or {}).get("tmdb") or {}).get("votes")
                or any(prov.get(k) for k in ("flatrate", "free", "ads", "rent", "buy"))
                or r.get("broadcaster") or r.get("studios")
                or _norm_title(r.get("title")) in aired
                or r["tmdb_id"] in reviewed)


def unmatched_airing_titles(path: Path | None = None) -> list[str]:
    """Titles from the latest TV-schedule run that matched no movie of ours ("Christmas in Canterbury ·
    Hallmark Channel · Dec 11 20:00"). Hand-entered rows ("(manual)") are reruns of movies we chose to
    leave out (Frozen, Ice Age), so they're skipped."""
    path = path or AIRINGS_RUNLOG
    try:
        lines = path.read_text().splitlines()
        last = json.loads(lines[-1]) if lines else {}
    except (OSError, ValueError):
        return []
    titles: list[str] = []
    for row in last.get("unmatched_titles") or []:
        if row.endswith("(manual)"):
            continue
        title = row.split(" · ")[0].strip()
        if title and title not in titles:
            titles.append(title)
    return titles


def title_picks(cur: dict) -> list[dict]:
    """Hand-picked movies named by title because nobody could look up a TMDB id yet (curation "include_titles":
    title, year, optional "aka" titles, source). Dec 11 2026 audit: three of that week's premieres were on the
    networks' own schedules and missing from the site."""
    return [x for x in cur.get("include_titles", []) if isinstance(x, dict) and x.get("title")]


def pick_titles(items: list[dict], search, exclude: set[int]) -> dict[int, str]:
    """{TMDB id: title} for each hand-picked title that has an exact title match in its year. search(title, year)
    is TMDB.search. A title TMDB doesn't have yet is skipped and tried again on the next refresh."""
    out: dict[int, str] = {}
    for item in items:
        for title in (item["title"], *item.get("aka", [])):
            tid = lists.pick(search(title, item.get("year")), title, item.get("year"))
            if tid and tid not in exclude:
                out[tid] = item["title"]
                break
    return out


def picked_by_title(records: list[dict], items: list[dict]) -> set[int]:
    """TMDB ids of the records a hand-picked title names (same title or "aka", same year). Works offline, so a
    re-score publishes them the same way the refresh does."""
    wanted = {(lists.norm(t), item.get("year")) for item in items for t in (item["title"], *item.get("aka", []))}
    return {r["tmdb_id"] for r in records if (lists.norm(r.get("title") or ""), r.get("year")) in wanted}


def long_enough(d: dict, min_runtime: int, this_year: int) -> bool:
    """A movie night, not a short. TMDB leaves runtime empty until a new movie airs, so an empty
    runtime is fine for this year's and next year's releases (otherwise this week's premieres vanish)."""
    mins = d.get("runtime") or 0
    if mins:
        return mins >= min_runtime
    year = (d.get("release_date") or "")[:4]
    return year.isdigit() and int(year) >= this_year


def mark_featured(records: list[dict], limit: int | None, secretly_limit: int | None = None,
                  require_mention: bool = False, feature: set[int] | None = None) -> None:
    """The launch set: the `limit` best-known Christmas movies, plus the `secretly_limit` best-known
    "Secretly Christmas" ones (those don't take spots from the main list). None publishes everything.
    require_mention: main-list movies must mention Christmas (see CHRISTMAS_WORDS) unless hand-picked
    in `feature` (hand-picks plus the frozen approved launch list); the rest stay in the dataset,
    unpublished, until someone reviews them."""
    feature = set(feature or ())
    keep: set[int] = set()
    for group, n in ((False, limit), (True, secretly_limit if secretly_limit is not None else limit)):
        pool = (r for r in records if bool(r.get("secretly")) == group
                and (group or not require_mention or mentions_christmas(r) or r["tmdb_id"] in feature))
        ranked = sorted(pool, key=notability, reverse=True)
        keep |= {r["tmdb_id"] for r in (ranked if n is None else ranked[:n])}
    for r in records:
        r["featured"] = r["tmdb_id"] in keep


def fetch(previous: list[dict]) -> tuple[list[dict], dict]:
    cur = load_curation()
    # .strip(): a stray space or newline pasted into a GitHub secret shouldn't break a run
    # TMDB is re-fetched every run (20h cache, so a same-day re-run is still free): where-to-watch changes daily in
    # December, and with the default 6-day cache the site showed week-old streaming data and npp/changes.py saw nothing.
    tmdb = TMDB(os.environ.get("TMDB_TOKEN", "").strip(), Http(CACHE / "tmdb", ttl_seconds=20 * 3600, min_interval=0.03))
    imdb = IMDbRatings(CACHE / "imdb")
    wiki = Wikidata(Http(CACHE / "wikidata", min_interval=1.0))
    exclude, include = set(cur["exclude"]), set(cur["include"])

    kw = tmdb.keyword_ids(cur["keywords"])
    log(f"keywords: {kw}")
    missing = set(cur["keywords"]) - set(kw)
    if missing:
        log(f"  (no exact TMDB keyword for: {sorted(missing)})")

    candidates: dict[int, dict] = {}
    for m in tmdb.discover(list(kw.values())):
        if m["id"] not in exclude and (m.get("vote_count", 0) >= cur["min_votes"] or m["id"] in include):
            candidates[m["id"]] = m
    for tid in include - exclude - set(candidates):
        candidates[tid] = {"id": tid}
    log(f"candidates: {len(candidates)}")

    gone: list[int] = []   # TMDB ids that no longer exist (merged or deleted entries)

    def details_of(tid: int) -> dict | None:
        """TMDB details, or None for an id TMDB no longer has: one stale id mustn't fail the whole refresh."""
        try:
            return tmdb.details(tid)
        except HttpError as e:
            if e.status != 404:
                raise
            gone.append(tid)
            log(f"  TMDB has no movie {tid} any more (404): skipped")
            return None

    # This season's premieres TMDB hasn't keyworded yet: a title search for recent years, plus the TV
    # schedule's unmatched titles (an exact title match from this year or last only).
    this_year = date.today().year
    recent: dict[int, dict] = {}
    for word in NEW_RELEASE_WORDS:
        for year in (this_year - 1, this_year, this_year + 1):
            recent.update(new_release_hits(tmdb.search_year(word, year), set(candidates) | set(recent), exclude))
    aired = unmatched_airing_titles()
    for title in aired:
        found = new_release_hits(tmdb.search(title, this_year), set(candidates) | set(recent), exclude)
        tid = lists.pick(list(found.values()), title, this_year)
        if tid:
            recent[tid] = found[tid]
    candidates.update(recent)
    log(f"new releases: {len(recent)} candidates the keywords missed ({len(aired)} unmatched TV titles checked)")

    # Hand-picked titles with no TMDB id known yet (curation "include_titles"): treated like "include" once found.
    by_title = pick_titles(title_picks(cur), tmdb.search, exclude)
    for tid in by_title:
        candidates.setdefault(tid, {"id": tid})
    include |= set(by_title)
    waiting = sorted({x["title"] for x in title_picks(cur)} - set(by_title.values()))
    if title_picks(cur):
        log(f"hand-picked titles: {len(by_title)} found on TMDB, {len(waiting)} not there yet {waiting}")

    details = []
    for i, tid in enumerate(candidates, 1):
        d = details_of(tid)
        if d is None:
            continue
        if long_enough(d, cur["min_runtime"], this_year) or tid in include:
            details.append(d)
        if i % 250 == 0:
            log(f"  details {i}/{len(candidates)}")
    from_recent = sorted({d["id"] for d in details} & set(recent))

    # Best-of list titles the keywords missed: look them up by title + year and add them as candidates.
    # They still need the minimum runtime (a list's 9-minute cartoon short isn't a movie night).
    listed = lists.load()
    missing, _ = lists.apply([catalog.build_record(d) for d in details], listed)
    from_lists, have = [], {d.get("id") for d in details}
    for item in missing:
        found = tmdb.find_imdb(item["imdb"]) if item.get("imdb") else tmdb.search(item["title"], item.get("year"))
        tid = item.get("tmdb") or lists.pick(found, item["title"], item.get("year"))
        if not tid or tid in exclude or tid in candidates:
            continue
        candidates[tid] = {"id": tid}
        d = details_of(tid)
        if d is not None and d.get("id") not in have and (d.get("runtime") or 0) >= cur["min_runtime"]:
            details.append(d)
            have.add(d.get("id"))
            from_lists.append(tid)
    log(f"best-of lists: {len(missing)} titles not found by keyword, {len(from_lists)} added by title search")

    records = [catalog.build_record(d) for d in details]

    # IMDb rating + votes, only from IMDb's official dataset (skipped if catalog.LICENSED_RATINGS drops IMDb)
    imdb_set = 0
    if "imdb" in catalog.LICENSED_RATINGS:
        found = imdb.ratings([r["imdb_id"] for r in records])
        imdb_set = sum(catalog.add_imdb(r, found.get(r["imdb_id"])) for r in records)
        log(f"IMDb dataset: ratings for {imdb_set} movies" + (f" (failed: {imdb.failed})" if imdb.failed else ""))

    # Rotten Tomatoes + Metacritic: Wikidata only (CC0)
    extra = wiki.critics([r["imdb_id"] for r in records])
    added = sum(catalog.add_critics(r, extra.get(r["imdb_id"]), "wikidata") for r in records)
    log(f"Wikidata: {added} critics scores added for {len(extra)} movies"
        + (f" (stopped early: {wiki.failed})" if wiki.failed else ""))

    # Original broadcaster (Wikidata P449): where a TV movie first aired, for the Hallmark/Lifetime/GAF shelves
    # Runs even when the critics query failed: until Dec 6 a critics timeout skipped this too, so no movie had a network.
    nets = wiki.broadcasters([r["imdb_id"] for r in records])
    for r in records:
        r["broadcaster"] = nets.get(r["imdb_id"]) or []
    log(f"Wikidata: original broadcaster for {sum(bool(r['broadcaster']) for r in records)} movies"
        + (f" (stopped early: {wiki.broadcaster_failed})" if wiki.broadcaster_failed else ""))

    # Fill gaps only after both enrichment services have supplied their current values.
    # A corrected IMDb match must never inherit ratings from the former match, and a saved value
    # from a source we no longer use (OMDb, before Dec 2026) is never carried forward.
    prior = {r["tmdb_id"]: r for r in previous}
    retained = certs_retained = 0
    unlicensed = sum(1 for r in previous for s, v in r.get("ratings", {}).items() if not catalog.licensed(s, v))
    for record in records:
        old = prior.get(record["tmdb_id"])
        if old is None:
            continue
        if not record.get("broadcaster") and old.get("broadcaster") and old.get("imdb_id") == record["imdb_id"]:
            record["broadcaster"] = old["broadcaster"]   # a Wikidata outage shouldn't drop a known network
        same_film = not record["imdb_id"] or old.get("imdb_id") == record["imdb_id"]
        if not record.get("certification") and old.get("certification") and same_film:
            record["certification"] = old["certification"]   # TMDB dropping a rating isn't evidence it has none
            certs_retained += 1
        if not record.get("advisories") and old.get("advisories") and same_film:
            record["advisories"] = old["advisories"]
        for source, rating in old.get("ratings", {}).items():
            if source != "tmdb" and record["imdb_id"] and old.get("imdb_id") != record["imdb_id"]:
                continue
            if source not in record["ratings"] and catalog.licensed(source, rating):
                record["ratings"][source] = rating
                retained += 1

    # Title-search hits: held back (off the site) unless something vouches for them, see vouched_for()
    aired, reviewed, recent_ids = aired_titles(), reviewed_ids(), set(recent)
    for r in records:
        r.pop("held", None)   # stored only when true, so the daily data diff stays small
        if r["tmdb_id"] in recent_ids and not vouched_for(r, aired, reviewed):
            r["held"] = True

    catalog.dedupe_ids(records)
    still_missing = finalise(records, cur)
    log(f"done: {len(records)} movies, {sum(r['featured'] for r in records)} featured, "
        f"{tmdb.http.live_requests} TMDB live requests")
    stats = {"ratings_retained": retained, "unlicensed_dropped": unlicensed, "tmdb_requests": tmdb.http.live_requests,
             "imdb": ("failed: " + imdb.failed if imdb.failed else "ok") if "imdb" in catalog.LICENSED_RATINGS else "off",
             "imdb_matched": imdb_set,
             "wikidata_added": added, "wikidata": "failed: " + wiki.failed if wiki.failed else "ok",
             "wikidata_broadcaster": ("failed: " + wiki.broadcaster_failed) if wiki.broadcaster_failed else "ok",
             "with_broadcaster": sum(bool(r.get("broadcaster")) for r in records),
             "certifications_retained": certs_retained,
             **({"tmdb_gone": sorted(gone)} if gone else {}),
             "new_releases_added": len(from_recent),
             "new_releases_held": sum(1 for r in records if r.get("held")),
             **({"picked_titles_waiting": waiting} if waiting else {}),
             "premiere_wide_over_limited": sum(1 for r in records if (r.get("premiere") or {}).get("limited")),
             "list_titles_added": len(from_lists), **lists.summary(records, listed, still_missing)}
    return records, stats


def fetch_holidays(christmas: list[dict]) -> tuple[dict[str, list[dict]], dict]:
    """Thanksgiving and Hanukkah (npp/holidays.py), after the Christmas fetch: same TMDB cache, so movies already
    fetched cost nothing. Never raises: a failure keeps the saved data/holidays.json and says so in the run log."""
    from . import holidays
    try:
        cur = load_curation()
        tmdb = TMDB(os.environ.get("TMDB_TOKEN", "").strip(), Http(CACHE / "tmdb", ttl_seconds=20 * 3600, min_interval=0.03))

        def details_of(tid: int) -> dict | None:
            try:
                return tmdb.details(tid)
            except HttpError as e:
                if e.status != 404:
                    raise
                return None
        data, stats = holidays.fetch(tmdb, cur, christmas, details_of, cur["min_runtime"], date.today().year, log)
        return data, stats | {"holidays": "ok", "holidays_tmdb_requests": tmdb.http.live_requests}
    except Exception as e:  # noqa: BLE001 - the Christmas refresh must still publish
        log(f"holidays: failed ({type(e).__name__}: {e}); keeping the saved data")
        return {}, {"holidays": f"failed: {type(e).__name__}: {str(e)[:150]}"}


FACT_FIELDS = {"year", "release_date", "certification", "premiere", "release", "title", "home_premiere"}


def apply_facts(r: dict, fact: dict) -> None:
    """Reviewed corrections from data/curation.json "facts", for values TMDB has wrong.

    Each entry names its source, so a fix can be re-checked later. "premiere" replaces TMDB's first US
    release (date, how, where); "release" wins over the derived release type (a Netflix special that TMDB
    files as a TV Movie); "year" also moves the movie's URL (the old one is kept as a redirect, see
    site/_redirects). Applied on every refresh and offline re-score, so a fix can't be lost to new data.
    """
    unknown = set(fact) - FACT_FIELDS - {"source", "why", "aka"}   # "aka": another title the source uses
    if unknown:
        raise ValueError(f"curation facts for {r['tmdb_id']}: unknown field(s) {sorted(unknown)}")
    if not fact.get("source"):
        raise ValueError(f"curation facts for {r['tmdb_id']}: every fix needs a source")
    then = (fact.get("premiere") or {}).get("then")   # the second US debut (streaming, then TV, or the reverse)
    if then is not None:
        first = fact["premiere"]
        if (set(then) != {"date", "how", "where"} or then["how"] not in ("tv", "streaming") or not then["where"]
                or then["how"] == first.get("how") or not first.get("date") or then["date"] < first["date"]):
            raise ValueError(f"curation facts for {r['tmdb_id']}: premiere \"then\" needs a date, a how (tv or "
                             f"streaming, not the premiere's own) and a where, on or after the premiere")
    # "home_premiere": where a foreign TV movie with no US release first aired at home (ZDF, TF1...). Kept apart
    # from "premiere" (the first US release) so it never puts a German TV movie on the US-only /new/ page.
    for key in ("certification", "release_date", "premiere", "title", "home_premiere"):   # "title": the US title; the URL stays
        if key in fact:
            r[key] = fact[key]
    if "year" in fact and fact["year"] != r.get("year"):
        r["year"] = fact["year"]
        r["id"] = catalog.slugify(r["title"], r["year"])


def finalise(records: list[dict], cur: dict, listed: dict | None = None) -> list[dict]:
    """Steps that need no network: curation overrides, best-of lists, scores, and the launch set.
    Returns the best-of list titles still missing from the catalog (for the run log)."""
    listed = lists.load() if listed is None else listed
    secretly = cur.get("secretly_christmas", {})
    feature = {int(i) for i in (*cur.get("feature", {}), *cur.get("approved", {}))}
    feature |= picked_by_title(records, title_picks(cur))   # hand-picked by title: published like a "feature" pick
    missing, on_a_list = lists.apply(records, listed)
    require = cur.get("require_christmas_mention", False)
    facts = {k: v for k, v in cur.get("facts", {}).items() if not k.startswith("_")}
    for r in records:
        catalog.strip_unlicensed(r)   # nothing from an unlicensed source is ever scored
        fact = facts.get(str(r["tmdb_id"]))
        if fact:
            apply_facts(r, fact)
        r["vibes"] = tags.derive(r, cur.get("vibes", {}).get(str(r["tmdb_id"])))
        r["release"] = (fact or {}).get("release") or tags.release_type(r)
        if r["release"] == "theatrical" and "theatrical" not in r["vibes"]:
            if (fact or {}).get("release") == "theatrical":   # a reviewed fact says it opened in cinemas
                r["vibes"] = sorted({*r["vibes"], "theatrical"})
            else:                                             # curation took it off
                r["release"] = None
        elif r["release"] != "theatrical" and "theatrical" in r["vibes"] and (fact or {}).get("release"):
            # A reviewed fact says it never opened in cinemas (direct-to-video, TV): TMDB's theatrical date must not
            # put it back on the Theaters filter. Dec 8 2026: a refresh re-tagged Krampus: The Christmas Devil.
            r["vibes"] = [v for v in r["vibes"] if v != "theatrical"]
        tags.align_premiere(r, pinned="premiere" in (fact or {}))   # rule R1: one answer to "how did it premiere"
        r["secretly"] = str(r["tmdb_id"]) in secretly or (
            # Critics and editors call it a Christmas movie but its plot summary never says so
            # (Kiss Kiss Bang Bang, About a Boy): it belongs in Secretly Christmas, not unpublished.
            require and r["tmdb_id"] in on_a_list and r["tmdb_id"] not in feature and not mentions_christmas(r))
    tags.franchise_sequels(records, cur.get("vibes", {}))   # needs every record's title and premiere network
    catalog.dedupe_ids(records)   # after facts: a corrected year changes a URL and could collide with another
    score_all(records, total_lists=len(lists.scoring_lists(listed)))
    mark_featured(records, cur.get("launch_limit"), cur.get("secretly_launch_limit"),
                  require_mention=require, feature=feature)
    excluded = set(cur.get("exclude", []))
    hand_picked = feature | set(cur.get("include", []))
    for r in records:   # excluded since the last refresh: off the site now, out of the dataset on the next fetch
        if r["tmdb_id"] in excluded:
            r["featured"] = False
        elif r.get("held") and r["tmdb_id"] not in feature:   # unvetted title-search hit
            r["featured"] = False
        # No year and no release date at all: usually an unreleased TMDB stub (Dec 7 2026 filter audit found 17,
        # some ranking on the Black leads list with no poster). Hidden until it has a date or someone hand-picks it.
        elif not r.get("year") and r["tmdb_id"] not in hand_picked:
            r["featured"] = False
    return missing


# -- run log ------------------------------------------------------------------------------------
def run_entry(old: list[dict], new: list[dict], stats: dict, status: str | None = None, error: str | None = None) -> dict:
    """One honest line per refresh: what ran, what changed, and anything that needed a human."""
    before, after = {r["tmdb_id"]: r for r in old}, {r["tmdb_id"]: r for r in new}
    changed = sum(1 for k in before.keys() & after.keys()
                  if (before[k].get("score"), before[k].get("providers")) != (after[k].get("score"), after[k].get("providers")))
    if status is None:
        status = "ok" if (stats.get("imdb", "ok") in ("ok", "off") and stats.get("wikidata", "ok") == "ok"
                         and stats.get("wikidata_broadcaster", "ok") == "ok" and not stats.get("tmdb_gone")) else "partial"
    entry = {
        "at": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "status": status,                      # ok | partial | failed
        "movies": len(after),
        "added": len(after.keys() - before.keys()),
        "removed": len(before.keys() - after.keys()),
        "changed": changed,                    # score or where-to-watch changed
        "with_imdb": sum(1 for r in new if "imdb" in r.get("ratings", {})),
        "with_critics": sum(1 for r in new if {"rt", "metacritic"} & r.get("ratings", {}).keys()),
        **stats,
    }
    entry["blank_where"] = blank_where(new)     # featured movies with no US where-to-watch at all
    # The jump check only compares movies that were in both runs, so a batch of newly added movies
    # (often too new to be on any service) can't trip it. Dec 7, 2026: 323 additions alone set it off.
    kept = before.keys() & after.keys()
    blank_before = blank_where([before[i] for i in kept])
    blank_after = blank_where([after[i] for i in kept])
    added_blank = blank_where([after[i] for i in after.keys() - before.keys()])
    if added_blank:
        entry["blank_where_added"] = added_blank
    warnings = []
    if old and blank_before and (blank_after - blank_before) / blank_before > BLANK_JUMP:
        warnings.append(f"blank where-to-watch slots jumped from {blank_before} to {blank_after} "
                        f"(+{(blank_after - blank_before) / blank_before:.0%}) among movies in both runs; "
                        "check the TMDB providers fetch")
    unplaced = sorted(r["title"] for r in new if r.get("featured") and seasons.season_of(r) == season_now()
                      and seasons.unplaced_streaming(r))
    if unplaced:
        warnings.append(f"{len(unplaced)} streaming premiere(s) with no platform and no US provider: "
                        + "; ".join(unplaced[:10]) + ("; ..." if len(unplaced) > 10 else ""))
    held = sorted(f"{r['title']} ({r['tmdb_id']})" for r in new if r.get("held"))
    if held:
        warnings.append(f"{len(held)} new title-search hit(s) held back, nothing vouches for them yet (to publish one, "
                        "add its id to data/tags-reviewed.json or curation feature): "
                        + "; ".join(held[:15]) + ("; ..." if len(held) > 15 else ""))
    if warnings:
        entry["warnings"] = warnings
    if error:
        entry["error"] = error
    return entry


BLANK_JUMP = 0.10   # warn when blank where-to-watch slots grow more than 10% between refreshes


def blank_where(records: list[dict]) -> int:
    return sum(1 for r in records if r.get("featured") and not seasons.watchable_somewhere(r))


def season_now() -> int:
    return seasons.current_season(seasons.today_us())


def mark_last_failed(error: str, new: bool = False) -> dict:
    """Record a refresh that was rejected after fetching (tests or build failed on the new data).

    The fetch step already wrote an ok/partial line for this run; turn it into an honest "failed"
    line. If the last line is already a failure (the fetch itself crashed), keep it and add the reason.
    new=True: nothing was logged for this run, so append a fresh "failed" line instead.
    """
    lines = RUNLOG.read_text().splitlines() if RUNLOG.exists() else []
    if lines and not new:
        entry = json.loads(lines[-1])
        if entry.get("status") != "failed":
            entry["fetched_status"] = entry.get("status")
            entry["status"] = "failed"
        entry["error"] = "; ".join(x for x in (entry.get("error"), error) if x)
        lines[-1] = json.dumps(entry, ensure_ascii=False)
    else:
        # Nothing was logged for this run yet (it died before or during fetching): add its own line
        entry = {"at": datetime.now(timezone.utc).isoformat(timespec="seconds"), "status": "failed", "error": error}
        lines.append(json.dumps(entry, ensure_ascii=False))
    RUNLOG.write_text("\n".join(lines) + "\n")
    return entry


def note_drift(path: Path) -> dict | None:
    """Add the refresh's data drift to this run's log line (Refresh data workflow, after the tests passed).

    path: the file the drift-tolerant tests wrote (tests/helpers.py data_expectation), one "Test.method: message"
    line per audited value that no longer holds in the fresh TMDB data. The run still publishes; the log line gets
    "data_drift" (which also sends the Discord card to #alerts) and a warning. Returns the updated entry, or None
    when there was no drift.
    """
    found = [x.strip() for x in (path.read_text().splitlines() if path.exists() else []) if x.strip()]
    lines = RUNLOG.read_text().splitlines() if RUNLOG.exists() else []
    if not found or not lines:
        return None
    entry = json.loads(lines[-1])
    entry["data_drift"] = found
    entry["warnings"] = [*entry.get("warnings", []),
                         f"{len(found)} audited value(s) changed in fresh TMDB data; published anyway. Pin the fact in "
                         "data/curation.json or update the test (the next PR's CI fails until then)"]
    lines[-1] = json.dumps(entry, ensure_ascii=False)
    RUNLOG.write_text("\n".join(lines) + "\n")
    return entry


def append_run(entry: dict) -> None:
    RUNLOG.parent.mkdir(parents=True, exist_ok=True)
    with RUNLOG.open("a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
