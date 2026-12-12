"""The catalog: turns raw TMDB responses (plus IMDb dataset and Wikidata ratings) into one clean, flat record per movie,
and reads/writes the committed dataset (data/movies.json).

The record shape is the contract between the pipeline and the site. It's documented in
README.md ("The dataset") and checked by tests/test_catalog.py.
"""
from __future__ import annotations

import json
import re
import unicodedata
from datetime import date
from pathlib import Path

US = "US"

# TMDB genre / keyword / company → our "vibes" (the filters people actually browse by)
GENRE_VIBES = {
    "Animation": "animated", "Comedy": "comedy", "Romance": "romance", "Family": "family",
    "Music": "musical", "Action": "action", "Thriller": "action", "Horror": "horror",
    "Drama": "drama", "Fantasy": "magic",
}
COMPANY_VIBES = {"hallmark": "hallmark", "crown media": "hallmark", "lifetime": "lifetime", "netflix": "netflix-original"}
KEYWORD_VIBES = {"musical": "musical", "holiday romance": "romance", "christmas horror": "horror"}


def slugify(title: str, year: int | None) -> str:
    s = unicodedata.normalize("NFKD", title).encode("ascii", "ignore").decode().lower()
    s = re.sub(r"['’]", "", s)
    s = re.sub(r"[^a-z0-9]+", "-", s).strip("-")
    return f"{s}-{year}" if year else s


def _year(date: str | None) -> int | None:
    return int(date[:4]) if date and len(date) >= 4 and date[:4].isdigit() else None


# Where each rating may come from. A rating with any other provenance (for example a value saved
# from OMDb before Dec 2026) is dropped and never scored: every number behind the Picks Score has
# to come from a source whose terms allow this use. TMDB's own rating carries no "via" tag.
# To stop using a source, delete its line here: its saved values are dropped on the next run.
LICENSED_RATINGS = {"tmdb": None, "rt": "wikidata", "metacritic": "wikidata"}
# IMDb is off: its dataset terms allow personal, non-commercial use only, and Brent asked IMDb for
# permission in Dec 2026. If IMDb says yes, add this line back and the IMDb ratings, the credit line
# and the About page text all come back on the next refresh and build.
IMDB_LICENSED = {"imdb": "imdb-dataset"}


def licensed(source: str, rating: dict) -> bool:
    return source in LICENSED_RATINGS and rating.get("via") == LICENSED_RATINGS[source]


def strip_unlicensed(record: dict) -> int:
    """Drop ratings that didn't come from a licensed source. Returns how many were dropped."""
    ratings = record.get("ratings", {})
    bad = [s for s, r in ratings.items() if not licensed(s, r)]
    for s in bad:
        del ratings[s]
    return len(bad)


def _directors(details: dict) -> str | None:
    """Director(s) from TMDB's credits, comma-separated like "Chris Columbus" or "Phil Lord, Christopher Miller"."""
    names: list[str] = []
    for c in details.get("credits", {}).get("crew", []):
        if c.get("job") == "Director" and c.get("name") and c["name"] not in names:
            names.append(c["name"])
    return ", ".join(names[:3]) or None


CAST_LIMIT = 5   # top-billed actors kept per movie: enough for "Starring" and for searching by actor


def _cast(details: dict) -> list[str]:
    """Top-billed actors from TMDB's credits (already fetched with the details, so no extra API call),
    in billing order: ["Will Ferrell", "James Caan", ...]. People search for Christmas movies by star."""
    names: list[str] = []
    for c in sorted(details.get("credits", {}).get("cast", []), key=lambda c: c.get("order", 999)):
        if c.get("name") and c["name"] not in names:
            names.append(c["name"])
        if len(names) == CAST_LIMIT:
            break
    return names


# TMDB's US release "note" is free text: usually the network ("Hallmark Channel"), sometimes junk
# ("Source: Facebook", "PBS (duration: 55:10)", a truncated URL). It is shown on movie pages and /new/ as
# "premiered on ...", so it is cleaned to a network name here, and dropped when it isn't one (Dec 9, 2026 audit:
# 25 published movies showed a junk note).
NETWORK_NAMES = (   # (lower-case substring, canonical name), first match wins; order matters
    ("hallmark hall of fame", "Hallmark Hall of Fame"), ("hall of fa", "Hallmark Hall of Fame"),
    ("hallmark movies & mysteries", "Hallmark Movies & Mysteries"), ("hallmark movies and mysteries", "Hallmark Movies & Mysteries"),
    ("hallmark mystery", "Hallmark Mystery"), ("hallmark movies now", "Hallmark Movies Now"), ("hallmark+", "Hallmark+"),
    ("hallmark channel", "Hallmark Channel"), ("great american family", "Great American Family"),
    ("great american pure flix", "Great American Pure Flix"), ("gac family", "GAC Family"), ("lifetime", "Lifetime"),
    ("prime video", "Prime Video"), ("amazon", "Prime Video"), ("netflix", "Netflix"), ("disney+", "Disney+"),
    ("disney plus", "Disney+"), ("disney channel", "Disney Channel"), ("abc family", "ABC Family"), ("freeform", "Freeform"),
    ("hbo max", "HBO Max"), ("paramount+", "Paramount+"), ("peacock", "Peacock"), ("apple tv", "Apple TV+"),
    ("hulu", "Hulu"), ("tubi", "Tubi"), ("youtube", "YouTube"), ("bet+", "BET+"), ("uptv", "UPtv"), ("up tv", "UPtv"),
    ("ion television", "ION"), ("pbs", "PBS"), ("the cw", "The CW"), ("usa network", "USA Network"), ("fox family", "Fox Family"),
    ("here! tv", "here! TV"),
)
NETWORK_EXACT = {"hallmark": "Hallmark", "ion": "ION", "up": "UPtv", "cbs": "CBS", "nbc": "NBC", "abc": "ABC", "fox": "FOX"}
NOT_A_NETWORK = re.compile(r"source|https?:|www\.|\.com|premiere|release|version|duration|presented|available|"
                           r"exclusive|broadcast|aired|\d|[(){}\[\];]", re.I)


def clean_network(note: str | None) -> str | None:
    """'Hallmark Channel' from TMDB's release note, or None when the note isn't a network name."""
    note = (note or "").strip()
    if not note:
        return None
    low = note.lower()
    if low in NETWORK_EXACT:
        return NETWORK_EXACT[low]
    for key, name in NETWORK_NAMES:
        if key in low:
            return name
    if len(note) > 30 or NOT_A_NETWORK.search(note):
        return None
    return note


def _certification(details: dict) -> str | None:
    for country in details.get("release_dates", {}).get("results", []):
        if country.get("iso_3166_1") == US:
            for rel in sorted(country.get("release_dates", []), key=lambda r: r.get("type", 9)):
                if rel.get("certification"):
                    return rel["certification"]
    return None


def _advisories(details: dict) -> list[str]:
    """Why it got its US rating ("Language", "Some Violence"): TMDB's release-date descriptors, in order."""
    out: list[str] = []
    for country in details.get("release_dates", {}).get("results", []):
        if country.get("iso_3166_1") == US:
            for rel in sorted(country.get("release_dates", []), key=lambda r: r.get("type", 9)):
                for d in rel.get("descriptors") or []:
                    d = (d or "").strip()
                    if d and d not in out:
                        out.append(d)
    return out


# TMDB release types → how a movie reached US viewers. 1 (festival premiere) and 5 (disc) aren't how
# people meet a new Christmas movie, so they never count as its premiere.
RELEASE_HOW = {2: "theaters", 3: "theaters", 4: "streaming", 6: "tv"}


# A cinema date that is not the opening people mean: a premiere night, a festival, a one-night event, a limited run.
EVENT_NOTE = re.compile(r"premiere|festival|limited|screening|one[- ]night|fathom|preview|re-?release|anniversary", re.I)


# Rule R6's cap: a wide date more than about six months after the limited run is a re-release (Brent, Dec 11 2026).
WIDE_GAP_DAYS = 183


def _days_between(first: str, later: str) -> int:
    return (date.fromisoformat(later) - date.fromisoformat(first)).days


def _wide_date(us_releases: list[dict]) -> str | None:
    """The earliest wide US cinema date: TMDB type 3 with no event note. None when TMDB has none."""
    days = sorted((rel.get("release_date") or "")[:10] for rel in us_releases
                  if rel.get("type") == 3 and not EVENT_NOTE.search(rel.get("note") or ""))
    days = [d for d in days if len(d) == 10]
    return days[0] if days else None


def _premiere(details: dict) -> dict | None:
    """The movie's US debut: {"date", "how", "where"}, from TMDB's US release dates.

    TMDB's top-level release_date is the earliest release anywhere (often a foreign or festival
    date), but a Hallmark movie's real debut is its US TV premiere. "where" is TMDB's free-text note
    (usually the network, like "Hallmark Channel"), kept only for TV and streaming debuts.
    None when TMDB has no dated US release; the site falls back to release_date.

    A wide cinema release wins over an earlier limited run or event (rule R6, Dec 11 2026 audit, finding F-15:
    The Family Man showed its Dec 12 premiere night, not the Dec 22 opening). The earlier date is kept as
    "limited". Only when nothing reached TV or digital before the wide date (so the type never changes) and the
    wide date is at most WIDE_GAP_DAYS after the limited one (later than that reads as a re-release, not the
    opening: the Dec 11 refresh moved an unpublished 1966 film 417 days; Brent approved the six-month cap Dec 11).
    """
    best, digital, early = None, None, None
    us = [rel for country in details.get("release_dates", {}).get("results", [])
          if country.get("iso_3166_1") == US for rel in country.get("release_dates", [])]
    for rel in us:
        how, day = RELEASE_HOW.get(rel.get("type")), (rel.get("release_date") or "")[:10]
        if how == "streaming" and len(day) == 10 and (digital is None or day < digital):
            digital = day
        if how in ("tv", "streaming") and len(day) == 10 and (early is None or day < early):
            early = day   # the first day it could be watched at home
        if how and len(day) == 10 and (best is None or day < best["date"]):
            note = (rel.get("note") or "").strip()
            best = {"date": day, "how": how, "where": clean_network(note) if how != "theaters" else None}
    if best is None:   # only a disc release (type 5): straight to video, like Disney's DVD sequels
        discs = sorted((rel.get("release_date") or "")[:10] for rel in us if rel.get("type") == 5)
        if discs and len(discs[0]) == 10:
            best = {"date": discs[0], "how": "video", "where": None}
    wide = _wide_date(us)
    if (best and best["how"] == "theaters" and wide and wide > best["date"] and (early is None or early > wide)
            and _days_between(best["date"], wide) <= WIDE_GAP_DAYS):   # later is a re-release, not the opening
        best["limited"], best["date"] = best["date"], wide
    if best and best["how"] == "theaters" and digital and digital > best["date"]:
        best["digital"] = digital   # when a theatrical movie goes to rent/stream: it has left "in theaters only"
    return best


def _trailer(details: dict) -> str | None:
    """The best YouTube trailer: English first, then any language (many international and older movies
    only have one in their own language), official before fan uploads, a trailer before a teaser."""
    vids = [v for v in details.get("videos", {}).get("results", [])
            if v.get("site") == "YouTube" and v.get("type") in ("Trailer", "Teaser")]
    vids.sort(key=lambda v: (v.get("iso_639_1") not in ("en", None), v.get("type") != "Trailer",
                             not v.get("official"), v.get("published_at", "")))
    return vids[0]["key"] if vids else None


def _providers(details: dict) -> dict:
    us = details.get("watch/providers", {}).get("results", {}).get(US, {})
    out = {"link": us.get("link")}
    for kind in ("flatrate", "free", "ads", "rent", "buy"):
        items = sorted(us.get(kind, []), key=lambda p: p.get("display_priority", 99))
        out[kind] = [{"id": p["provider_id"], "name": p["provider_name"], "logo": p.get("logo_path")} for p in items]
    return out


def add_imdb(record: dict, rating: dict | None) -> bool:
    """Set the IMDb rating from IMDb's dataset (replacing any saved value). Returns True if set."""
    if rating and "imdb" in LICENSED_RATINGS and rating.get("via") == LICENSED_RATINGS["imdb"]:
        record["ratings"]["imdb"] = {"value": rating["value"], "votes": rating["votes"], "via": rating["via"]}
        return True
    return False


def add_critics(record: dict, extra: dict | None, via: str) -> int:
    """Fill in critics scores the record is missing from a second source. Returns how many were added."""
    added = 0
    for src, val in (extra or {}).items():
        if src in ("rt", "metacritic") and src not in record["ratings"] and LICENSED_RATINGS.get(src) == via:
            record["ratings"][src] = {"value": val, "via": via}
            added += 1
    return added


def vibes_for(details: dict) -> list[str]:
    v = {GENRE_VIBES[g["name"]] for g in details.get("genres", []) if g["name"] in GENRE_VIBES}
    for c in details.get("production_companies", []):
        v |= {tag for key, tag in COMPANY_VIBES.items() if key in c.get("name", "").lower()}
    for k in details.get("keywords", {}).get("keywords", []):
        if (tag := KEYWORD_VIBES.get(k["name"].lower())):
            v.add(tag)
    year = _year(details.get("release_date"))
    if year and year < 1975:
        v.add("classic")
    return sorted(v)


# Where a movie first aired says more about "Hallmark movie" or "Netflix original" than the production
# company does: Netflix commissions from independent studios (The Christmas Chronicles is 1492 Pictures),
# and Hallmark's company credit is often missing. TMDB's US release note names the network.
NETWORK_VIBES = (("netflix", "netflix-original"), ("hallmark", "hallmark"), ("lifetime", "lifetime"))
CONCERT_WORDS = re.compile(r"\bconcert|\blive\b|\bspecial\b|\bshow\b", re.I)


def is_concert(r: dict) -> bool:
    """Filmed concerts, variety specials and music specials: TMDB files them under "Music",
    which used to put Garth & Trisha Live! on the Musicals shelf next to White Christmas.
    Animated specials (Santa, Baby!) and pure music documentaries (Wham!, Sacred Music) stay out."""
    kw_set = {k.lower() for k in r.get("keywords", [])}
    genres = r.get("genres", [])
    if "musical" in kw_set or "Animation" in genres:
        return False
    kw = " ".join(kw_set)
    return ("Music" in genres and
            ("concert" in kw or "special" in kw or bool(CONCERT_WORDS.search(r.get("title") or ""))))


def derived_vibes(r: dict) -> list[str]:
    """Vibes that follow from fields already in the record, so they can be re-derived offline
    (python -m npp score) without another API call. Origins only ever get added here."""
    v = set(r.get("vibes", []))
    where = ((r.get("premiere") or {}).get("where") or "").lower()
    p = r.get("premiere") or {}
    if (p.get("tmdb_how") or p.get("how")) in ("tv", "streaming"):   # TMDB's own type (tags.align_premiere keeps it)
        v |= {tag for key, tag in NETWORK_VIBES if key in where}
    if is_concert(r):
        v.discard("musical")
        v.add("concert")
    return sorted(v)


def build_record(details: dict, extra: dict | None = None) -> dict:
    """One movie, flattened. Everything the site needs and nothing it doesn't.
    extra: ratings from the other sources, already tagged with their "via" (unlicensed ones are ignored)."""
    year = _year(details.get("release_date"))
    ratings = {"tmdb": {"value": details.get("vote_average") or None, "votes": details.get("vote_count") or 0}}
    if not ratings["tmdb"]["value"]:
        ratings.pop("tmdb")
    ratings |= {s: dict(r) for s, r in (extra or {}).items() if s != "tmdb" and licensed(s, r)}
    return {
        "id": slugify(details["title"], year),
        "tmdb_id": details["id"],
        "imdb_id": details.get("external_ids", {}).get("imdb_id") or details.get("imdb_id"),
        "title": details["title"],
        "original_title": details.get("original_title"),
        "lang": details.get("original_language") or None,
        "year": year,
        "release_date": details.get("release_date") or None,
        "premiere": _premiere(details),
        "runtime": details.get("runtime") or None,
        "certification": _certification(details),
        "advisories": _advisories(details),
        "overview": (details.get("overview") or "").strip(),
        "tagline": (details.get("tagline") or "").strip() or None,
        "genres": [g["name"] for g in details.get("genres", [])],
        "vibes": vibes_for(details),
        "keywords": sorted(k["name"] for k in details.get("keywords", {}).get("keywords", [])),
        "poster": details.get("poster_path"),
        "backdrop": details.get("backdrop_path"),
        "trailer": _trailer(details),
        "director": _directors(details),
        "cast": _cast(details),
        "studios": [c["name"] for c in details.get("production_companies", []) if c.get("name")],
        "popularity": round(details.get("popularity") or 0, 2),
        "ratings": ratings,
        "providers": _providers(details),
    }


def dedupe_ids(records: list[dict]) -> None:
    """Two movies with the same title and year get the TMDB id appended to the second slug."""
    seen: set[str] = set()
    for r in sorted((r for r in records if "id" in r), key=lambda r: r["tmdb_id"]):
        if r["id"] in seen:
            r["id"] = f"{r['id']}-{r['tmdb_id']}"
        seen.add(r["id"])


# -- the committed dataset ----------------------------------------------------------------------
def load(path: Path) -> list[dict]:
    return json.loads(path.read_text()) if path.exists() else []


def save(path: Path, records: list[dict]) -> None:
    """Sorted by TMDB id with one key per line, so a weekly refresh produces a readable git diff."""
    path.parent.mkdir(parents=True, exist_ok=True)
    records = sorted(records, key=lambda r: r["tmdb_id"])
    path.write_text(json.dumps(records, indent=1, ensure_ascii=False, sort_keys=False) + "\n")
