"""Leaving soon: "Scheduled to leave Netflix Dec 31", in advance, from a licensed source.

npp/changes.py can only see a departure after it happens. Advance dates come from the
Streaming Availability API by Movie of the Night (free Basic plan via RapidAPI, key in the
SA_RAPIDAPI_KEY Actions secret). Its terms allow use on public sites with a visible credit,
and don't allow redistributing the dataset, so:

- We ask one question per refresh: "which movies are scheduled to leave the 9 big US services
  in the next 31 days?" (the /changes endpoint, change_type=expiring), soonest first.
- We keep only movies that are already in our catalog AND still on that service in our own
  data, and store just (tmdb_id, service, date) in data/leaving.json. Never the raw response.
- The free plan is 1,000 requests a month, hard limit. MAX_PAGES per run (25 changes a page)
  keeps a daily December refresh under 500 a month (half the plan, room for re-runs), and the HTTP cache (20h) makes a same-day
  re-run free. If the list is longer than MAX_PAGES, we keep the soonest dates and the run log says so.
- No key, or the API fails: the previous file stays as it was and the run log says why.
  Dates in the past are never shown, so an old file just shrinks quietly.
"""
from __future__ import annotations

import json
from datetime import date, datetime, timezone
from pathlib import Path

HOST = "streaming-availability.p.rapidapi.com"
URL = f"https://{HOST}/changes"
MAX_PAGES = 16          # 16 pages x 25 = up to 400 expiring movies per run; ~496 requests a month in December
# (raised from 8 on Dec 7 2026: 8 pages (200 movies) left later dates unchecked, so pre-Christmas departures were missed)

# The API's service ids for our big 1-tap services (site.SERVICES keys; Hallmark+, Philo and fubo aren't API catalogs).
# Subscription catalogs only:
# a movie leaving a rent/buy store isn't what anyone means by "leaving Netflix".
API_SERVICES = {"netflix": "netflix", "prime": "prime", "disney": "disney", "hulu": "hulu", "hbo": "max",
                "peacock": "peacock", "paramount": "paramount", "amc": "amc", "apple": "apple"}

CREDIT_NAME = "Streaming Availability API by Movie of the Night"
CREDIT_URL = "https://www.movieofthenight.com/about/api"


def params(cursor: str | None = None) -> dict:
    p = {"country": "us", "change_type": "expiring", "item_type": "show", "show_type": "movie",
         "catalogs": ",".join(f"{s}.subscription" for s in API_SERVICES), "order_direction": "asc"}
    if cursor:
        p["cursor"] = cursor
    return p


def tmdb_movie_id(show: dict) -> int | None:
    """The API writes TMDB ids as "movie/238" (series are "tv/...", which we never want)."""
    kind, _, num = str(show.get("tmdbId") or "").partition("/")
    return int(num) if kind == "movie" and num.isdigit() else None


def parse(page: dict) -> list[dict]:
    """One API page -> [{"tmdb_id", "service", "date"}] for changes with a known date on our services."""
    shows = page.get("shows") or {}
    out = []
    for c in page.get("changes") or []:
        svc = API_SERVICES.get(((c.get("service") or {}).get("id") or ""))
        ts = c.get("timestamp")
        tid = tmdb_movie_id(shows.get(str(c.get("showId")), {}))
        if c.get("changeType") == "expiring" and svc and ts and tid:
            out.append({"tmdb_id": tid, "service": svc,
                        "date": datetime.fromtimestamp(int(ts), timezone.utc).date().isoformat()})
    return out


def fetch(http, key: str, max_pages: int = MAX_PAGES) -> tuple[list[dict], dict]:
    """(items, stats). Pages through the soonest expiring movies, up to max_pages requests."""
    headers = {"X-RapidAPI-Key": key, "X-RapidAPI-Host": HOST}
    items, cursor, pages, more = [], None, 0, True
    while more and pages < max_pages:
        page = http.get_json(URL, params(cursor), headers=headers, cache_if=lambda d: "changes" in d)
        pages += 1
        items += parse(page)
        more, cursor = bool(page.get("hasMore")), page.get("nextCursor")
        more = more and bool(cursor)
    return items, {"pages": pages, "truncated": more}


def keep(items: list[dict], catalog: list[dict], today: date) -> list[dict]:
    """Only movies we list, still on that service in our own data, leaving today or later.
    One date per (movie, service): the earliest."""
    from .site import services   # lazy: site imports the whole page layer
    on = {m["tmdb_id"]: set(services(m)) for m in catalog}
    best: dict[tuple[int, str], str] = {}
    for x in items:
        k = (x["tmdb_id"], x["service"])
        if x["service"] in on.get(x["tmdb_id"], set()) and x["date"] >= today.isoformat():
            best[k] = min(best.get(k, x["date"]), x["date"])
    return sorted(({"tmdb_id": t, "service": s, "date": d} for (t, s), d in best.items()),
                  key=lambda x: (x["date"], x["tmdb_id"], x["service"]))


def run(http, key: str, catalog: list[dict], path: Path, today: date) -> dict:
    """Refresh data/leaving.json. Returns the run-log fields; never raises (leaving dates are a bonus)."""
    if not key:
        return {"leaving": "skipped: no SA_RAPIDAPI_KEY"}
    try:
        items, st = fetch(http, key)
    except Exception as e:  # keep yesterday's file; the run log says what happened
        return {"leaving": f"failed: {type(e).__name__}: {str(e)[:160]}"}
    kept = keep(items, catalog, today)
    save(path, {"checked": today.isoformat(), "items": kept})
    stats = {"leaving": "ok", "leaving_matched": len(kept), "leaving_seen": len(items),
             "leaving_requests": http.live_requests}
    if st["truncated"]:
        stats["leaving_truncated"] = f"stopped at {st['pages']} pages; later dates not checked this run"
    return stats


def upcoming(data: dict, today: date) -> list[dict]:
    """What the site shows: dates from today on, soonest first, each tagged with when we checked."""
    checked = data.get("checked", "")
    return [x | {"checked": checked} for x in data.get("items", []) if x["date"] >= today.isoformat()]


def load(path: Path) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def save(path: Path, data: dict) -> None:
    items = data.get("items", [])
    body = ",\n".join("    " + json.dumps(x) for x in items)
    path.write_text(f'{{\n  "checked": {json.dumps(data.get("checked", ""))},\n  "items": [\n{body}{chr(10) if items else ""}  ]\n}}\n')
