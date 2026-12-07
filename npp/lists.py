"""Best-of lists: how many published "best Christmas movies" lists name each movie.

data/lists.json holds the titles and years from ~two dozen editorial lists (Rotten Tomatoes,
Empire, Variety, EW, The Guardian...). They do two jobs:

1. Buzz. A movie that keeps turning up on critics' and editors' lists is one people actually
   reach for at Christmas. The count feeds a small bonus in the Picks Score (npp/score.py).
2. Coverage. Every list title should be in our catalog. The pipeline finds movies through TMDB's
   Christmas keywords, so a Christmas movie nobody tagged (Kiss Kiss Bang Bang, the 1961
   Babes in Toyland) would be silently missing. List titles that match nothing are looked up on
   TMDB by title and year and added as candidates, and anything still unmatched goes in the run log.

Only titles and years are stored, never a list's text or its order: which movies a list names is a
fact, the writing and the ranking are the publisher's. The site shows a count and links to sources.
"""
from __future__ import annotations

import json
import re
import unicodedata
from collections import defaultdict
from pathlib import Path

LISTS = Path(__file__).resolve().parent.parent / "data" / "lists.json"

# Words lists add or drop that TMDB doesn't (or vice versa): "Dr. Seuss' The Grinch" = "The Grinch"
_PREFIX = re.compile(r"^(dr\.? seuss'?s?|disney'?s|tim burton'?s|national lampoon'?s|dolly parton'?s)\s+")


def norm(title: str) -> str:
    """A matching key: lowercase, no accents or punctuation, no articles. Keeps non-Latin letters."""
    t = unicodedata.normalize("NFKD", title)
    t = "".join(c for c in t if not unicodedata.combining(c)).casefold().replace("&", " and ")
    t = _PREFIX.sub("", t)
    t = re.sub(r"[^\w ]+", " ", t)
    t = re.sub(r"\b(the|a|an)\b", " ", t)
    t = re.sub(r"\bst\b", "street", t)
    return re.sub(r"\s+", " ", t).strip()


def load(path: Path = LISTS) -> dict:
    return json.loads(path.read_text()) if path.exists() else {"lists": []}


def scoring_lists(data: dict) -> list[dict]:
    """The lists that count toward Buzz (coverage_only ones are just checked for missing movies)."""
    return [L for L in data.get("lists", []) if not L.get("coverage_only")]


def wanted(data: dict) -> list[dict]:
    """Every in-scope list entry: {"title", "year", "tmdb"?, "lists": [list ids]}, one per movie."""
    out: dict[tuple, dict] = {}
    for L in data.get("lists", []):
        for item in L["items"]:
            if item.get("skip"):
                continue
            key = (item["tmdb"],) if item.get("tmdb") else (norm(item["title"]), item.get("year"))
            entry = out.setdefault(key, {k: v for k, v in item.items() if k in ("title", "year", "tmdb", "imdb")} | {"lists": []})
            if L["id"] not in entry["lists"]:
                entry["lists"].append(L["id"])
    return list(out.values())


def _index(records: list[dict]) -> dict[str, list[dict]]:
    idx: dict[str, list[dict]] = defaultdict(list)
    for r in records:
        for t in {r.get("title") or "", r.get("original_title") or ""} - {""}:
            idx[norm(t)].append(r)
    return idx


def match(item: dict, records_by_id: dict[int, dict], idx: dict[str, list[dict]]) -> dict | None:
    """The record a list entry means: a pinned TMDB id, else same title within a year (release dates
    differ by country), preferring the better-known movie when remakes share a title and year."""
    if item.get("tmdb"):
        return records_by_id.get(item["tmdb"])
    hits = idx.get(norm(item["title"]), [])
    if item.get("year"):
        hits = [r for r in hits if r.get("year") and abs(r["year"] - item["year"]) <= 1]
    # the exact year beats a better-known namesake a year off (Jack Frost 1997, the horror one, vs 1998)
    return max(hits, key=lambda r: (r.get("year") == item.get("year"), r.get("popularity") or 0), default=None)


def apply(records: list[dict], data: dict) -> tuple[list[dict], set[int]]:
    """Set r["lists"] (ids of the scoring lists naming the movie) on every record that has any.
    Returns (in-scope entries that matched nothing, TMDB ids of every record named on any list)."""
    by_id, idx = {r["tmdb_id"]: r for r in records}, _index(records)
    counted = {L["id"] for L in scoring_lists(data)}
    found: dict[int, set[str]] = defaultdict(set)
    missing, matched = [], set()
    for item in wanted(data):
        r = match(item, by_id, idx)
        if r is None:
            missing.append(item)
            continue
        matched.add(r["tmdb_id"])
        found[r["tmdb_id"]] |= set(item["lists"]) & counted
    for r in records:   # assign in place so a re-score doesn't reorder fields (quieter data diffs)
        if found.get(r["tmdb_id"]):
            r["lists"] = sorted(found[r["tmdb_id"]])
        else:
            r.pop("lists", None)
    return missing, matched


def pick(results: list[dict], title: str, year: int | None = None) -> int | None:
    """From TMDB search results, the id of the movie whose title really is `title`: the exact year first,
    then the best-known."""
    key = norm(title)
    same = [m for m in results if key in (norm(m.get("title") or ""), norm(m.get("original_title") or ""))]
    exact = lambda m: bool(year) and (m.get("release_date") or "")[:4] == str(year)
    return max(same, key=lambda m: (exact(m), m.get("vote_count") or 0))["id"] if same else None


def summary(records: list[dict], data: dict, missing: list[dict]) -> dict:
    """Run-log numbers: how much of the lists we cover, and what's still missing (and why it matters)."""
    entries = wanted(data)
    unpublished = [r for r in records if r.get("lists") and not r.get("featured")]
    return {
        "lists": len(scoring_lists(data)),
        "list_titles": len(entries),
        "list_titles_missing": len(missing),
        "list_titles_unpublished": len(unpublished),
        **({"missing_titles": sorted(f"{m['title']} ({m.get('year')})" for m in missing)[:40]} if missing else {}),
    }
