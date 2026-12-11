"""What Christmas movies are on TV: live and upcoming airings, matched to our movie list.

Sources, best first (a better source wins when two disagree):

1. manual: data/airings_manual.json, airings typed in by hand from networks' own press
   releases and announcements (facts in our words, one source link each).
2. tvmaze: the TVmaze API's US schedule (CC BY-SA 4.0, credit + link required). TVmaze lists
   series and yearly specials, plus a few "collection" shows whose episodes are TV movies
   (Hallmark's Countdown to Christmas). It does not list one-off TV movies or most reruns.
3. tmdb: US TV premieres already in data/movies.json (`premiere.how == "tv"` with a network).
   Date only, so they show "time TBC" unless another source gives the time.

We never scrape network websites: their terms forbid automated access. The complete feed
(every airing on every channel) is a paid license from a listings company; see the build note.

Times. TV channels list prime time on the East Coast feed; the West Coast feed airs the same
clock time three hours later, and Central/Mountain watch the East feed an hour/two earlier.
So every airing keeps its Eastern clock time (`et`) plus the real UTC instant of the East feed,
and the page works out the other zones from that.

Rules learned on the sister site (Clubhouse Tonight): rank sources, mark conflicts "time TBC"
instead of guessing, and re-check everything in the next week on every run (each run pulls the
whole 14-day window fresh). Every run appends one line to data/airings_runs.jsonl.
"""
from __future__ import annotations

import json
import os
import re
import unicodedata
from datetime import date, datetime, timedelta, timezone
from pathlib import Path

from . import catalog, pipeline, seasons
from .http import Http

ROOT = Path(__file__).resolve().parent.parent
OUT = ROOT / "data" / "airings.json"
RUNLOG = ROOT / "data" / "airings_runs.jsonl"
MANUAL = ROOT / "data" / "airings_manual.json"
TVMAZE = "https://api.tvmaze.com"
WINDOW_DAYS = 14
RANK = {"manual": 0, "tvmaze": 1, "tmdb": 2}
CONFLICT_MINUTES = 15   # two sources more than this far apart on the same airing -> "time TBC"

try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
except Exception:  # no tz database: fixed EST is close enough in Nov-Jan
    ET = timezone(timedelta(hours=-5))

# Words that make an unmatched title worth a line in the run log ("maybe a new movie we don't have").
HOLIDAY = re.compile(r"\b(christmas|xmas|holidays?|santa|noel|navidad|mistletoe|jingle|sleigh|reindeer|yule(tide)?|"
                     r"north pole|nutcracker|grinch|scrooge|carols?|elf|elves|merry|wreath|ornament|holly|eggnog|tinsel|"
                     r"gingerbread|hanukkah|chanukah|kwanzaa|snowman|frosty|rudolph|nativity|advent)\b", re.I)
# Kinds of TVmaze shows that are never movies, even with "Christmas" in the name.
NOT_MOVIES = {"News", "Talk Show", "Game Show", "Sports", "Reality"}


# -- titles -------------------------------------------------------------------------------------
def norm(title: str) -> str:
    """'Dr. Seuss' How the Grinch Stole Christmas!' -> 'dr seuss how the grinch stole christmas'."""
    t = unicodedata.normalize("NFKD", title or "").encode("ascii", "ignore").decode().lower()
    t = t.replace("&", " and ").replace("’", "'")
    t = re.sub(r"\(\d{4}\)\s*$", "", t)            # "A Christmas Carol (1984)"
    t = re.sub(r"[^a-z0-9]+", " ", t).strip()
    t = re.sub(r"^(the|a|an) ", "", t)
    return re.sub(r"\s+", " ", t)


def title_index(movies: list[dict], aliases: dict[str, list[str]] | None = None) -> dict[str, list[dict]]:
    """Normalized title -> movies with that title (title, original title and curation aliases)."""
    idx: dict[str, list[dict]] = {}
    for m in movies:
        names = {m["title"], m.get("original_title") or ""} | set((aliases or {}).get(str(m.get("tmdb_id")), []))
        for n in names:
            k = norm(n)
            if k and m not in idx.setdefault(k, []):
                idx[k].append(m)
    return idx


def strip_prefixes(t: str) -> list[str]:
    """Extra keys for titles TV listings dress up: "Dr. Seuss' ...", "Disney's ...", "... (encore)"."""
    out = [t]
    t2 = re.sub(r"^(dr seuss|tim burton s|disney pixar s|disney s|disney|mariah carey s|hallmark s|hallmark|lifetime s|lifetime|freeform s|abc s|nbc s|cbs s)\s+", "", t)
    t2 = re.sub(r"\s+(encore|special|the movie|movie|premiere)$", "", t2)
    t2 = re.sub(r"^(the|a|an) ", "", t2)
    if t2 != t:
        out.append(t2)
    return out


def match(names: list[str], idx: dict[str, list[dict]], year: int | None = None,
          network: str | None = None) -> tuple[dict | None, bool]:
    """Best movie for the first name that matches, and whether the pick was ambiguous (remakes)."""
    for raw in names:
        for k in strip_prefixes(norm(raw)):
            cands = idx.get(k) or []
            if not cands:
                continue
            if len(cands) == 1:
                return cands[0], False
            net = (network or "").lower()
            def fit(m: dict) -> tuple:
                p = m.get("premiere") or {}
                wheres = [w.lower() for w in (p.get("where"), (p.get("then") or {}).get("where")) if w]
                same_net = bool(net and any(w in net or net in w for w in wheres))
                close = -abs((m.get("year") or 0) - year) if year else 0
                return (same_net, close, m.get("popularity") or 0)
            best = max(cands, key=fit)
            sure = bool(network and fit(best)[0]) or bool(year and best.get("year") == year)
            return best, not sure
    return None, False


# -- sources ------------------------------------------------------------------------------------
def window(today: date, days: int = WINDOW_DAYS) -> list[date]:
    return [today + timedelta(days=i) for i in range(days)]


def to_et(instant: datetime) -> datetime:
    return instant.astimezone(ET)


def from_tvmaze(entries: list[dict], idx: dict[str, list[dict]]) -> tuple[list[dict], list[str], list[str]]:
    """TVmaze schedule entries -> airings of movies on our list, plus unmatched holiday titles and ambiguous picks."""
    out, unmatched, ambiguous = [], [], []
    for x in entries:
        show = x.get("show") or (x.get("_embedded") or {}).get("show") or {}
        if not x.get("airstamp") or show.get("type") in NOT_MOVIES:
            continue
        net = (show.get("network") or show.get("webChannel") or {}).get("name") or ""
        ep, sh = x.get("name") or "", show.get("name") or ""
        prem = show.get("premiered") or ""
        year = int(prem[:4]) if prem[:4].isdigit() else None
        start = datetime.fromisoformat(x["airstamp"].replace("Z", "+00:00"))
        mins = x.get("runtime") or show.get("runtime") or show.get("averageRuntime") or 0
        special = "special" in (x.get("type") or "")
        # A collection show's episodes are the movies (Countdown to Christmas); a special is its own
        # show (Rudolph). Guards stop a sitcom episode called "Miracle on 34th Street" from matching:
        # an episode title only counts in a movie-length slot, a show title only for a special or a long slot.
        names = ([ep] if ep and ep != sh and mins >= 75 else []) + ([sh] if special or mins >= 75 else [])
        m, amb = match(names, idx, year=year if names[:1] == [sh] else None, network=net) if names else (None, False)
        mins = mins or 120
        if not m:
            label = ep if HOLIDAY.search(ep or "") else sh
            if HOLIDAY.search(label or ""):
                unmatched.append(f"{label} · {net} · {to_et(start):%b %d %H:%M}")
                # A movie-length holiday title in a movie block that we don't have yet (a brand-new
                # premiere): still worth showing, unlinked and marked new.
                if mins >= 75 and ep and ep != sh and HOLIDAY.search(f"{ep} {sh}"):
                    out.append({**airing(None, net, start, mins, "tvmaze", url=x.get("url")), "title": ep})
            continue
        if amb:
            ambiguous.append(f"{ep or sh} -> {m['id']}")
        out.append(airing(m, net, start, mins, "tvmaze", url=x.get("url")))
    return out, unmatched, ambiguous


def from_tmdb(movies: list[dict], days: list[date]) -> list[dict]:
    """TV premieres on our list in the window: date and network only (time TBC)."""
    out = []
    for m in movies:
        first = m.get("premiere") or {}
        for p in (first, first.get("then") or {}):   # "then": the TV debut of a movie that streamed first
            if p.get("how") != "tv" or not p.get("where") or not p.get("date"):
                continue
            try:
                d = date.fromisoformat(p["date"][:10])
            except ValueError:
                continue
            if d in days:
                start = datetime(d.year, d.month, d.day, 20, 0, tzinfo=ET)   # placeholder slot; shown as "time TBC"
                out.append(airing(m, p["where"], start, m.get("runtime") or 90, "tmdb", tbc=True, premiere=True))
    return out


def from_manual(rows: list[dict], idx: dict[str, list[dict]], days: list[date],
                by_id: dict[str, dict] | None = None) -> tuple[list[dict], list[str]]:
    """Hand-entered airings: {"title", "network", "date": "2026-12-06", "time_et": "20:00", "source": url, "premiere"?,
    "movie"?: our id, to pin a listing whose title doesn't match ("Santa Buddies: The Legend of Santa Paws")}."""
    out, unmatched = [], []
    for r in rows:
        try:
            d = date.fromisoformat(r["date"])
        except (KeyError, ValueError):
            continue
        if d not in days:
            continue
        tbc = not r.get("time_et")
        hh, mm = (int(v) for v in (r.get("time_et") or "20:00").split(":"))
        start = datetime(d.year, d.month, d.day, hh, mm, tzinfo=ET)
        m = (by_id or {}).get(r.get("movie") or "")
        if not m:
            m, _ = match([r["title"]], idx, year=r.get("year"), network=r.get("network"))
        if not m:
            unmatched.append(f'{r["title"]} · {r.get("network")} · {d:%b %d} (manual)')
            if not HOLIDAY.search(r["title"]):   # a network's holiday block also runs Frozen and Ice Age: not Christmas movies
                continue
            out.append({**airing(None, r.get("network") or "", start, r.get("runtime") or 120, "manual", tbc=tbc,
                                 premiere=bool(r.get("premiere")), url=r.get("source")), "title": r["title"]})
            continue
        out.append(airing(m, r.get("network") or "", start, r.get("runtime") or m.get("runtime") or 120, "manual",
                          tbc=tbc, premiere=bool(r.get("premiere")), url=r.get("source")))
    return out, unmatched


def airing(m: dict | None, network: str, start: datetime, mins: int, source: str, tbc: bool = False,
           premiere: bool = False, url: str | None = None) -> dict:
    start = start.astimezone(timezone.utc)
    return {"movie": m["id"] if m else None, "title": m["title"] if m else "", "network": network,
            "start": start.strftime("%Y-%m-%dT%H:%M:%SZ"),
            "end": (start + timedelta(minutes=int(mins))).strftime("%Y-%m-%dT%H:%M:%SZ"),
            "et": to_et(start).strftime("%Y-%m-%dT%H:%M"), "tbc": tbc, "premiere": premiere,
            "sources": [source], "urls": [url] if url else []}


# -- merging ------------------------------------------------------------------------------------
def same_network(a: str, b: str) -> bool:
    a, b = norm(a), norm(b)
    return bool(a and b and (a == b or a in b or b in a))


def merge(airings: list[dict]) -> tuple[list[dict], int]:
    """One row per movie, network and Eastern date. Better sources win; time conflicts become 'time TBC'."""
    airings = sorted(airings, key=lambda a: RANK[a["sources"][0]])
    kept: list[dict] = []
    conflicts = 0
    for a in airings:
        key_day = a["et"][:10]
        twin = next((k for k in kept if (k["movie"] or norm(k["title"])) == (a["movie"] or norm(a["title"]))
                     and k["et"][:10] == key_day and same_network(k["network"], a["network"])), None)
        if twin is None:
            # tvmaze can list the same movie twice a night (8 PM and a midnight encore): those stay separate rows
            kept.append(a)
            continue
        if not a["tbc"] and not twin["tbc"]:
            gap = abs((datetime.fromisoformat(a["start"][:-1]) - datetime.fromisoformat(twin["start"][:-1])).total_seconds()) / 60
            if gap > 90:            # a different showing that night, not a disagreement
                kept.append(a)
                continue
            if gap > CONFLICT_MINUTES:
                twin["tbc"] = True
                conflicts += 1
        elif twin["tbc"] and not a["tbc"] and a["sources"][0] != "tmdb":
            for f in ("start", "end", "et"):     # a dated premiere gets its time from a better-timed source
                twin[f] = a[f]
            twin["tbc"] = False
        twin["premiere"] = twin["premiere"] or a["premiere"]
        twin["sources"] = sorted(set(twin["sources"]) | set(a["sources"]), key=RANK.get)
        twin["urls"] = list(dict.fromkeys(twin["urls"] + a["urls"]))
    kept.sort(key=lambda a: (a["start"], a["network"], a["title"]))
    return kept, conflicts


# -- the run ------------------------------------------------------------------------------------
def fetch_tvmaze(http, days: list[date]) -> tuple[list[dict], list[str]]:
    entries, errors = [], []
    for d in days:
        try:
            entries += http.get_json(f"{TVMAZE}/schedule", {"country": "US", "date": d.isoformat()})
        except Exception as e:  # one bad day shouldn't sink the run; it's logged and the run is "partial"
            errors.append(f"tvmaze {d}: {type(e).__name__}: {e}"[:200])
    return entries, errors


def build_airings(movies: list[dict], today: date, tvmaze_entries: list[dict], manual_rows: list[dict],
                  aliases: dict[str, list[str]] | None = None) -> tuple[dict, dict]:
    """Pure: sources in, (airings.json payload, run-log stats) out. Tested without the network."""
    published = [m for m in movies if m.get("featured", True)]
    idx = title_index(published, aliases)
    days = window(today)
    tv, unmatched_tv, ambiguous = from_tvmaze(tvmaze_entries, idx)
    tm = from_tmdb(published, days)
    man, unmatched_man = from_manual(manual_rows, idx, days, {m["id"]: m for m in published})
    # keep only what's in the window (TVmaze dates are its own; the ET date decides)
    first, last = days[0].isoformat(), days[-1].isoformat()
    rows, conflicts = merge([a for a in tv + tm + man if first <= a["et"][:10] <= last])
    stats = {"tvmaze_entries": len(tvmaze_entries), "airings": len(rows),
             "matched": sum(1 for a in rows if a["movie"]),
             "by_source": {s: sum(1 for a in rows if s in a["sources"]) for s in RANK},
             "time_tbc": sum(1 for a in rows if a["tbc"]), "conflicts": conflicts,
             "unmatched_titles": sorted(set(unmatched_tv + unmatched_man))[:60],
             "ambiguous": sorted(set(ambiguous))[:30]}
    payload = {"generated": datetime.now(timezone.utc).strftime("%Y-%m-%dT%H:%M:%SZ"),
               "window": [first, last], "airings": rows}
    return payload, stats


def load(path: Path = OUT) -> dict:
    return json.loads(path.read_text()) if path.exists() else {"generated": None, "window": None, "airings": []}


def run(today: date | None = None, http=None) -> dict:
    """Fetch, match, save data/airings.json and append one honest line to the run log."""
    today = today or seasons.today_us()
    http = http or Http(cache_dir=ROOT / ".cache" / "tvmaze", ttl_seconds=3 * 3600, min_interval=0.6)
    movies = catalog.load(pipeline.CATALOG)
    aliases = {k: v for k, v in pipeline.load_curation().get("aliases", {}).items() if not k.startswith("_")}
    manual = json.loads(MANUAL.read_text()).get("airings", []) if MANUAL.exists() else []
    entries, errors = fetch_tvmaze(http, window(today))
    if os.environ.get("AIRINGS_DUMP"):   # debugging aid for the workflow: a trimmed copy of what TVmaze sent
        keep = [{"name": x.get("name"), "type": x.get("type"), "airstamp": x.get("airstamp"), "runtime": x.get("runtime"),
                 "show": {k: (x.get("show") or {}).get(k) for k in ("name", "type", "genres", "premiered", "runtime")}
                 | {"network": ((x.get("show") or {}).get("network") or {}).get("name")}} for x in entries]
        Path(os.environ["AIRINGS_DUMP"]).write_text(json.dumps(keep, indent=0))
    payload, stats = build_airings(movies, today, entries, manual, aliases)
    days_ok = WINDOW_DAYS - len(errors)
    status = "ok" if not errors else ("partial" if days_ok else "failed")
    entry = {"at": payload["generated"], "status": status, "days_ok": days_ok, "of": WINDOW_DAYS, **stats,
             "live_requests": http.live_requests, "errors": errors[:10]}
    if status != "failed":   # a failed run keeps yesterday's airings (still good for most of the window)
        OUT.write_text(json.dumps(payload, indent=1, ensure_ascii=False) + "\n")
    with RUNLOG.open("a") as f:
        f.write(json.dumps(entry, ensure_ascii=False) + "\n")
    return entry
