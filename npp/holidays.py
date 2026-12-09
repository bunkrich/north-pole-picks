"""Thanksgiving and Hanukkah: their own sections next to the Christmas catalog (Brent, Dec 9 2026).

Each holiday gets a browse page (/thanksgiving/, /hanukkah/) with the same search, filters and sort as the home page,
its own /<holiday>/movies.json, and a movie page for every movie that isn't already a Christmas movie.

Where the movies come from:
  1. data/holidays.json, written by the Refresh data workflow (fetch() below): TMDB movies with the holiday's keywords,
     plus hand-picks in curation.json ("thanksgiving" / "hanukkah"), minus "holiday_exclude". A movie needs the holiday
     in its title or plot summary (like the Christmas rule), unless it was hand-picked.
  2. Christmas movies that are also about the holiday, from the published Christmas catalog: an interfaith movie
     (Christmas + Hanukkah) or a Thanksgiving-to-Christmas story shows on both, with one movie page.

Nothing here changes the Christmas catalog, its rankings or its list pages. Scores use the Christmas catalog's averages
(score.catalog_means), so a Picks Score means the same thing on every page.
"""
from __future__ import annotations

import json
import re
from dataclasses import dataclass
from pathlib import Path

from . import catalog, score, tags

ROOT = Path(__file__).resolve().parents[1]
PATH = ROOT / "data" / "holidays.json"


@dataclass(frozen=True)
class Holiday:
    key: str
    label: str
    emoji: str
    keywords: tuple[str, ...]   # TMDB keyword names (resolved to ids at run time; missing ones are logged)
    words: re.Pattern           # the holiday has to be in the title or plot summary
    blurb: str                  # one line under the page heading

    @property
    def path(self) -> str:
        return f"/{self.key}/"


HOLIDAYS = {
    "thanksgiving": Holiday(
        "thanksgiving", "Thanksgiving", "🦃",
        ("thanksgiving", "thanksgiving dinner", "thanksgiving day", "friendsgiving"),
        re.compile(r"thanksgiving|friendsgiving|\bpilgrims?\b|turkey day", re.I),
        "Family dinners, road trips home and the long weekend in between."),
    "hanukkah": Holiday(
        "hanukkah", "Hanukkah", "🕎",
        ("hanukkah", "chanukah", "menorah", "festival of lights"),
        re.compile(r"hanukk?ah|chanukk?ah|\bmenorah|festival of lights|\bdreidel|\blatkes?\b", re.I),
        "Eight nights of love stories, family comedies and interfaith holidays."),
}


def mentions(r: dict, h: Holiday) -> bool:
    return bool(h.words.search(f"{r.get('title') or ''}\n{r.get('original_title') or ''}\n{r.get('overview') or ''}"))


def hand_picked(cur: dict, key: str) -> set[int]:
    return {int(k) for k in cur.get(key, {}) if not str(k).startswith("_")}


def excluded(cur: dict, key: str) -> set[int]:
    return {int(i) for i in (cur.get("holiday_exclude") or {}).get(key, [])}


# -- the refresh: TMDB -> data/holidays.json ---------------------------------------------------------------------
def fetch(tmdb, cur: dict, christmas: list[dict], details_of, min_runtime: int, this_year: int,
          log=print) -> tuple[dict[str, list[dict]], dict]:
    """{holiday: [records]} plus run-log stats. details_of(tid) is the Christmas fetch's cached TMDB details lookup."""
    from .pipeline import long_enough   # lazy: pipeline imports this module
    means = score.catalog_means(christmas)
    out: dict[str, list[dict]] = {}
    stats: dict = {}
    for key, h in HOLIDAYS.items():
        kw = tmdb.keyword_ids(list(h.keywords))
        if missing := sorted(set(h.keywords) - set(kw)):
            log(f"  {key}: no exact TMDB keyword for {missing}")
        picks, skip = hand_picked(cur, key), excluded(cur, key)
        ids = {m["id"] for m in tmdb.discover(list(kw.values()))} if kw else set()
        records = []
        for tid in sorted((ids | picks) - skip):
            d = details_of(tid)
            if d is None or not (long_enough(d, min_runtime, this_year) or tid in picks):
                continue
            r = catalog.build_record(d)
            if tid not in picks and not mentions(r, h):
                continue
            records.append(r)
        finalise(records, cur, means)
        out[key] = sorted(records, key=lambda r: r["tmdb_id"])
        stats[f"{key}_movies"] = len(records)
        log(f"{h.label}: {len(records)} movies ({len(ids)} with the keywords, {len(picks)} hand-picked)")
    return out, stats


def finalise(records: list[dict], cur: dict, means: dict[str, float]) -> None:
    """Tags and scores, the same way the Christmas catalog gets them (no network)."""
    for r in records:
        catalog.strip_unlicensed(r)
        r["vibes"] = tags.derive(r, cur.get("vibes", {}).get(str(r["tmdb_id"])))
        r["release"] = tags.release_type(r)
        r["secretly"] = False
        r["featured"] = bool(r.get("year"))   # no year: usually an unreleased TMDB stub
        r["score"] = score.score(r.get("ratings", {}), means)
    catalog.dedupe_ids(records)


def load(path: Path | None = None) -> dict[str, list[dict]]:
    path = path or PATH
    return json.loads(path.read_text()) if path.exists() else {}


def save(data: dict[str, list[dict]], path: Path | None = None) -> None:
    """Sorted, one key per line, like data/movies.json, so a refresh is a readable diff."""
    (path or PATH).write_text(json.dumps({k: sorted(v, key=lambda r: r["tmdb_id"]) for k, v in sorted(data.items())},
                               indent=1, ensure_ascii=False) + "\n")


# -- the site: one section per holiday ---------------------------------------------------------------------------
def section(key: str, stored: list[dict], christmas: list[dict], cur: dict) -> list[dict]:
    """The movies on /<key>/: stored holiday movies plus published Christmas movies about the holiday, once each.
    A Christmas movie keeps its Christmas record (and movie page); `holiday_only` marks the others."""
    h, skip = HOLIDAYS[key], excluded(cur, key)
    picks = hand_picked(cur, key)
    seen: dict[int, dict] = {}
    for m in christmas:
        if m["tmdb_id"] in skip or m.get("secretly"):
            continue
        # Hanukkah: the hand-reviewed "Hanukkah & interfaith" tag counts too (Eight Crazy Nights' summary never says it)
        about = mentions(m, h) or (key == "hanukkah" and "hanukkah" in m.get("vibes", []))
        if about or m["tmdb_id"] in picks:
            seen[m["tmdb_id"]] = m
    for r in stored:
        if r["tmdb_id"] not in seen and r["tmdb_id"] not in skip and r.get("featured"):
            seen[r["tmdb_id"]] = dict(r, holiday_only=True)
    return list(seen.values())
