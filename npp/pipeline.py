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
from pathlib import Path

from . import catalog, lists, tags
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
CHRISTMAS_WORDS = re.compile(
    r"christmas|x-?mas|\bsanta|\bnoel|\bnoël|\byule|\badvent\b|mistletoe|nativity|"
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

    details = []
    for i, tid in enumerate(candidates, 1):
        d = details_of(tid)
        if d is None:
            continue
        if (d.get("runtime") or 0) >= cur["min_runtime"] or tid in include:
            details.append(d)
        if i % 250 == 0:
            log(f"  details {i}/{len(candidates)}")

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
             "list_titles_added": len(from_lists), **lists.summary(records, listed, still_missing)}
    return records, stats


FACT_FIELDS = {"year", "release_date", "certification", "premiere", "release", "title"}


def apply_facts(r: dict, fact: dict) -> None:
    """Reviewed corrections from data/curation.json "facts", for values TMDB has wrong.

    Each entry names its source, so a fix can be re-checked later. "premiere" replaces TMDB's first US
    release (date, how, where); "release" wins over the derived release type (a Netflix special that TMDB
    files as a TV Movie); "year" also moves the movie's URL (the old one is kept as a redirect, see
    site/_redirects). Applied on every refresh and offline re-score, so a fix can't be lost to new data.
    """
    unknown = set(fact) - FACT_FIELDS - {"source", "why"}
    if unknown:
        raise ValueError(f"curation facts for {r['tmdb_id']}: unknown field(s) {sorted(unknown)}")
    if not fact.get("source"):
        raise ValueError(f"curation facts for {r['tmdb_id']}: every fix needs a source")
    for key in ("certification", "release_date", "premiere", "title"):   # "title": the US title; the URL stays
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
        r["secretly"] = str(r["tmdb_id"]) in secretly or (
            # Critics and editors call it a Christmas movie but its plot summary never says so
            # (Kiss Kiss Bang Bang, About a Boy): it belongs in Secretly Christmas, not unpublished.
            require and r["tmdb_id"] in on_a_list and r["tmdb_id"] not in feature and not mentions_christmas(r))
    catalog.dedupe_ids(records)   # after facts: a corrected year changes a URL and could collide with another
    score_all(records, total_lists=len(lists.scoring_lists(listed)))
    mark_featured(records, cur.get("launch_limit"), cur.get("secretly_launch_limit"),
                  require_mention=require, feature=feature)
    excluded = set(cur.get("exclude", []))
    for r in records:   # excluded since the last refresh: off the site now, out of the dataset on the next fetch
        if r["tmdb_id"] in excluded:
            r["featured"] = False
    return missing


# -- run log ------------------------------------------------------------------------------------
def run_entry(old: list[dict], new: list[dict], stats: dict, status: str | None = None, error: str | None = None) -> dict:
    """One honest line per refresh: what ran, what changed, and anything that needed a human."""
    from datetime import datetime, timezone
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
    if error:
        entry["error"] = error
    return entry


def mark_last_failed(error: str, new: bool = False) -> dict:
    """Record a refresh that was rejected after fetching (tests or build failed on the new data).

    The fetch step already wrote an ok/partial line for this run; turn it into an honest "failed"
    line. If the last line is already a failure (the fetch itself crashed), keep it and add the reason.
    new=True: nothing was logged for this run, so append a fresh "failed" line instead.
    """
    from datetime import datetime, timezone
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


def append_run(entry: dict) -> None:
    RUNLOG.parent.mkdir(parents=True, exist_ok=True)
    with RUNLOG.open("a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
