"""Research extras for movie pages: where it's set and filmed, fun facts, connections, Christmas level,
box office, awards, December TV airings and how much people look it up.

Everything here is read from data/research/ (built by tools/research_fetch.py and tools/research_merge.py)
and never fetched at build time. Every fact keeps the URL it came from, and the movie page shows it.

Sources, in order of preference for each field:
  web.json        our own write-up from per-movie web research (top movies first), a source per fact
  wikidata.json   Wikidata statements (CC0): narrative location, filming location, series, awards, box office
  pageviews.json  English Wikipedia pageviews from the Wikimedia API (CC0): our search-interest signal
  tv-2026.json    December 2026 TV schedule facts with the schedule page each came from
"""
from __future__ import annotations

import json
import math
import re
from datetime import date
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
DIR = ROOT / "data" / "research"

US_STATES = {
    "Alabama", "Alaska", "Arizona", "Arkansas", "California", "Colorado", "Connecticut", "Delaware", "Florida", "Georgia",
    "Hawaii", "Idaho", "Illinois", "Indiana", "Iowa", "Kansas", "Kentucky", "Louisiana", "Maine", "Maryland",
    "Massachusetts", "Michigan", "Minnesota", "Mississippi", "Missouri", "Montana", "Nebraska", "Nevada", "New Hampshire",
    "New Jersey", "New Mexico", "New York", "North Carolina", "North Dakota", "Ohio", "Oklahoma", "Oregon", "Pennsylvania",
    "Rhode Island", "South Carolina", "South Dakota", "Tennessee", "Texas", "Utah", "Vermont", "Virginia", "Washington",
    "West Virginia", "Wisconsin", "Wyoming"}
COUNTRIES = {"GB": "the UK", "CA": "Canada", "FR": "France", "IE": "Ireland", "DE": "Germany", "IT": "Italy",
             "ES": "Spain", "NO": "Norway", "SE": "Sweden", "FI": "Finland", "AT": "Austria", "CZ": "the Czech Republic",
             "JP": "Japan", "AU": "Australia", "MX": "Mexico", "BE": "Belgium", "NL": "the Netherlands", "DK": "Denmark",
             "IS": "Iceland", "PL": "Poland", "HU": "Hungary", "RU": "Russia", "IN": "India", "PH": "the Philippines"}
# City hubs: (slug, label, pattern on the place name). Neighborhoods and suburbs roll up to the city.
CITY_HUBS = [
    ("new-york-city", "New York City", r"\bnew york city\b|^manhattan|^brooklyn|greenwich village|upper (?:east|west) side|"
                                       r"midtown|^harlem|^queens\b|^the bronx|^staten island|^nyc\b|rockefeller"),
    ("chicago", "Chicago", r"\bchicago\b|^winnetka"),
    ("los-angeles", "Los Angeles", r"\blos angeles\b|^hollywood|^lax\b"),
    ("london", "London", r"\blondon\b|^finchley|^notting hill|^westminster|^mayfair"),
    ("boston", "Boston", r"^boston\b"),
    ("san-francisco", "San Francisco", r"^san francisco\b"),
    ("paris", "Paris", r"^paris\b"),
    ("las-vegas", "Las Vegas", r"^las vegas\b"),
    ("miami", "Miami", r"^miami\b"),
    ("pittsburgh", "Pittsburgh", r"^pittsburgh\b"),
    ("philadelphia", "Philadelphia", r"^philadelphia\b"),
    ("seattle", "Seattle", r"^seattle\b"),
    ("washington-dc", "Washington, D.C.", r"^washington,? d\.?c\.?|^washington$"),
    ("toronto", "Toronto", r"^toronto\b"),
    ("north-pole", "the North Pole", r"^north pole\b|^santa'?s (?:village|workshop)|^elfhelm"),
]
MAIN_PLACES = 2                  # only a movie's first two settings count for place pages (later ones are side trips)
PLACE_MIN = 4                    # a place page needs at least this many shown movies
MAJOR_AWARD = re.compile(r"Academy Award|Golden Globe|BAFTA|British Academy|Primetime Emmy|Annie Award|Grammy|"
                         r"Screen Actors Guild|Critics' Choice", re.I)
LEVEL_LABELS = {5: "All about Christmas", 4: "Very Christmassy", 3: "Christmas backdrop", 2: "A little Christmas",
                1: "Barely Christmas"}


def load(d: Path = DIR) -> dict:
    def read(name: str) -> dict:
        p = d / name
        return json.loads(p.read_text()) if p.exists() else {}
    return {"web": read("web.json").get("movies", {}), "wikidata": read("wikidata.json").get("movies", {}),
            "pageviews": read("pageviews.json").get("movies", {}), "tv": read("tv-2026.json")}


def slug(s: str) -> str:
    return re.sub(r"[^a-z0-9]+", "-", s.lower()).strip("-")


def hubs_for(p: dict) -> list[tuple[str, str]]:
    """The place pages a place belongs on: a city hub, else its US state, else its country."""
    name = (p.get("place") or "").strip()
    low = name.lower()
    if not name:
        return []
    for s, label, pat in CITY_HUBS:
        if re.search(pat, low) and (not p.get("fictional") or s == "north-pole"):
            if s == "washington-dc" and low == "washington" and p.get("region") not in ("District of Columbia", "D.C."):
                continue
            return [(s, label)]
    if p.get("fictional") and not p.get("region"):
        return []
    region = (p.get("region") or "").split(",")[0].strip()
    state = region if region in US_STATES else name if name in US_STATES else None
    if state and (p.get("country") in (None, "", "US")):
        return [(slug(state), state)]
    cc = p.get("country") or ""
    if cc in COUNTRIES:
        return [(slug(COUNTRIES[cc].removeprefix("the ")), COUNTRIES[cc])]
    return []


STREET = re.compile(r"\s*\([^)]*\d+[^)]*\b(?:Ave|Avenue|St|Street|Rd|Road|Lane|Ln|Blvd|Boulevard|Drive|Dr|Way|Court|Ct)\b[^)]*\)", re.I)


def place_text(p: dict) -> str:
    """Display name for a place. Street addresses (someone's house) are dropped: the town is enough."""
    name, region = STREET.sub("", p.get("place") or ""), p.get("region") or ""
    if region and region not in name and region != name and not (region in US_STATES and "New York City" in name):
        name = f"{name}, {region}"
    return name


TOO_BROAD = {"Earth", "Europe", "United States", "Australian continent", "North America", "World"}
REAL_NO_COUNTRY = {"Antarctica", "Switzerland", "Amsterdam", "North Pole"}


def wd_places(items: list[dict], wd: str | None) -> list[dict]:
    """Wikidata places → our place shape. Wikidata gives the place's own label, the area it sits in and the country."""
    out = []
    for x in items:
        if x.get("name") in TOO_BROAD:
            continue
        region = x.get("within") if x.get("cc") == "US" and x.get("within") in US_STATES else None
        out.append({"place": x["name"], "region": region, "country": x.get("cc"),
                    "fictional": not x.get("cc") and x["name"] not in REAL_NO_COUNTRY,
                    "source": f"https://www.wikidata.org/wiki/{wd}" if wd else None})
    return out


def interest_scores(pv: dict) -> dict[str, dict]:
    """Search interest from Wikipedia pageviews: December 2025 views, last full month, and a 0-100 score
    (log scale against the catalog's busiest article), plus each movie's rank."""
    rows = {}
    for k, r in pv.items():
        mo = r.get("monthly", {})
        months = sorted(mo)
        rows[k] = {"article": r.get("article"), "dec_2025": mo.get("202512"),
                   "last_month": (months[-1], mo[months[-1]]) if months else None,
                   "year": sum(mo[m] for m in months[-12:]) if months else 0}
    ranked = sorted((k for k in rows if rows[k]["dec_2025"]), key=lambda k: rows[k]["dec_2025"], reverse=True)
    top = rows[ranked[0]]["dec_2025"] if ranked else 1
    for i, k in enumerate(ranked, 1):
        rows[k]["rank"], rows[k]["of"] = i, len(ranked)
        rows[k]["score"] = round(100 * math.log10(1 + rows[k]["dec_2025"]) / math.log10(1 + top))
    return rows


def norm(t: str) -> str:
    return re.sub(r"[^a-z0-9]+", "", (t or "").lower().removeprefix("the "))


def build(movies: list[dict], data: dict | None = None, today: date | None = None) -> dict[str, dict]:
    """movie id → extras for the movie page (only keys that have something to show)."""
    data = load() if data is None else data
    today = today or date.today()
    by_imdb = {m["imdb_id"]: m for m in movies if m.get("imdb_id")}
    by_title: dict[str, list[dict]] = {}
    for m in movies:
        by_title.setdefault(norm(m["title"]), []).append(m)

    def find(title: str | None, year: int | None, imdb: str | None = None) -> dict | None:
        if imdb and imdb in by_imdb:
            return by_imdb[imdb]
        n = norm(title or "")
        hits = by_title.get(n, [])
        if year:
            hits = [m for m in hits if abs((m.get("year") or 0) - year) <= 1]
        if not hits and year and n:   # "Home Alone 4: Taking Back the House" is "Home Alone 4" in our catalog
            hits = [m for k, ms in by_title.items() if len(k) >= 6 and (n.startswith(k) or k.startswith(n))
                    for m in ms if m.get("year") == year]
        return hits[0] if len(hits) == 1 else None

    interest = interest_scores(data["pageviews"])
    airings: dict[int, list[dict]] = {}
    for a in (data["tv"] or {}).get("airings", []):
        if a.get("tmdb_id") and a.get("date") and a["date"] >= today.isoformat():
            airings.setdefault(a["tmdb_id"], []).append(a)
    out: dict[str, dict] = {}
    for m in movies:
        k = str(m["tmdb_id"])
        w, wd = data["web"].get(k) or {}, data["wikidata"].get(k) or {}
        wdurl = f"https://www.wikidata.org/wiki/{wd['wikidata']}" if wd.get("wikidata") else None
        x: dict = {}
        if w.get("checked"):    # double-checked against sources: show only what survived, no unchecked fill-ins
            wd = {"wikidata": wd.get("wikidata")}
        x["set_in"] = w.get("set_in") or wd_places(wd.get("set_in", []), wd.get("wikidata"))[:3]
        x["filmed_in"] = w.get("filmed_in") or wd_places(wd.get("filmed_in", []), wd.get("wikidata"))[:4]
        x["facts"] = w.get("facts") or []
        links = []
        for c in w.get("connections") or []:
            links.append(c | {"movie": (find(c.get("title"), c.get("year")) or {}).get("id")})
        if not links:
            rel = {"follows": "prequel", "followed_by": "sequel", "remade_as": "remake", "remake_of": "remake_of",
                   "adapted_as": "adapted_as", "based_on": "based_on"}
            for c in wd.get("links", []):
                if c["rel"] in rel and c.get("title"):
                    links.append({"type": rel[c["rel"]], "title": c["title"], "year": c.get("year"), "source": wdurl,
                                  "movie": (find(c["title"], c.get("year"), c.get("imdb_id")) or {}).get("id")})
        x["connections"] = [c for c in links if c.get("movie") != m["id"]][:5]
        x["level"] = w.get("christmas_level")
        bo = w.get("box_office")
        if not bo and wd.get("box_office") and wd["box_office"].get("area") in (None, "Q13780930") \
                and (m.get("premiere") or {}).get("how") != "tv":
            bo = {"worldwide_usd": wd["box_office"]["usd"] if wd["box_office"].get("area") == "Q13780930" else None,
                  "gross_usd": wd["box_office"]["usd"], "budget_usd": (wd.get("budget") or {}).get("usd"), "source": wdurl}
        x["box_office"] = bo
        x["awards"] = w.get("awards") or [
            {"text": f"Won the {a['name']}", "year": a.get("year"), "source": wdurl}
            for a in wd.get("awards", []) if a["kind"] == "won" and MAJOR_AWARD.search(a["name"] or "")][:4]
        x["tv"] = sorted(airings.get(m["tmdb_id"], []), key=lambda a: (a["date"], a.get("time_et") or ""))[:5]
        x["interest"] = interest.get(k)
        out[m["id"]] = {kk: v for kk, v in x.items() if v}
    return out


def place_pages(movies: list[dict], extras: dict[str, dict]) -> list[tuple[str, str, list[dict]]]:
    """(slug, label, movies best first) for each place with at least PLACE_MIN shown movies set there."""
    groups: dict[str, tuple[str, list[dict]]] = {}
    for m in movies:
        seen = set()
        for p in (extras.get(m["id"]) or {}).get("set_in", [])[:MAIN_PLACES]:
            for s, label in hubs_for(p):
                if s not in seen:
                    seen.add(s)
                    groups.setdefault(s, (label, []))[1].append(m)
    return sorted(((s, label, ms) for s, (label, ms) in groups.items() if len(ms) >= PLACE_MIN),
                  key=lambda t: (-len(t[2]), t[0]))


def checked_label(data: dict | None = None) -> str:
    """'Dec 6' for the day the TV schedules were read."""
    tv = (load() if data is None else data).get("tv") or {}
    try:
        d = date.fromisoformat((tv.get("checked_at") or "")[:10])
    except ValueError:
        return ""
    return f"{d:%b} {d.day}"
