"""/hallmark/: Hallmark Christmas movies on TV tonight and over the next two weeks.

The same schedule as /on-tv/ (same rows, same site/ontv.js for time zones and "on right now"), narrowed to
Hallmark Channel, Hallmark Mystery and Hallmark Family, with two sources merged:

1. data/research/tv-2026.json: Hallmark's own published daily schedule and a day-by-day listings article,
   read by the research pass (facts only: title, channel, date, Eastern time, and the page each came from;
   docs/RESEARCH-2026-12-06.md). Rows carry a TMDB id when the research matched one.
2. data/airings.json: the twice-daily airings run (TVmaze's Countdown to Christmas premieres, manual rows).

Matching: by TMDB id first. Rows the research couldn't match (mostly 2026 premieres added to our catalog
after the research ran) fall back to the title, but only onto a movie that premiered on a Hallmark channel,
so a Hallmark "Road to Christmas" never links to someone else's film of the same name. Rows that still
don't match show unlinked ("Not in our guide yet"): Hallmark's December channels air only holiday movies.
Nothing here is invented: no row exists without a source page.

/on-tv/ reuses schedule() with keys=ONTV_KEYS, which adds Great American Family (title fallback only onto
movies that premiered on GAF), so both pages show the same merged, de-duplicated rows.
"""
from __future__ import annotations

import json
from datetime import date, datetime
from pathlib import Path

from . import airings as air
from . import ontv, site
from .icons import icon

e = site.e
ROOT = Path(__file__).resolve().parent.parent
RESEARCH_TV = ROOT / "data" / "research" / "tv-2026.json"
CHANNELS = (("hc", "Hallmark Channel"), ("hm", "Hallmark Mystery"), ("hf", "Hallmark Family"))
ONTV_CHANNELS = CHANNELS + (("gaf", "Great American Family"),)   # the research channels /on-tv/ shows
HALLMARK_KEYS = tuple(k for k, _ in CHANNELS)
ONTV_KEYS = tuple(k for k, _ in ONTV_CHANNELS)
SLOT_MINUTES = 120   # Hallmark's schedule runs in two-hour slots
MAX_SLOT = 180       # a gap longer than this between rows on a channel means a missing row, not a long movie


def channel_key(network: str) -> str | None:
    """'Hallmark Movies & Mysteries' / 'Hallmark Mystery' -> 'hm'; anything not Hallmark -> None."""
    n = (network or "").lower()
    if "hallmark" not in n:
        return None
    if "myster" in n:
        return "hm"
    if "family" in n or "drama" in n:
        return "hf"
    return "hc"


def network_key(network: str) -> str | None:
    """channel_key() plus Great American Family ('gaf'; once GAC Family)."""
    n = (network or "").lower()
    if "great american" in n or "gac family" in n:
        return "gaf"
    return channel_key(network)


def label(key: str) -> str:
    return dict(ONTV_CHANNELS)[key]


def load_research(path: Path = RESEARCH_TV) -> dict:
    return json.loads(path.read_text()) if path.exists() else {}


def is_hallmark_movie(m: dict) -> bool:
    return "hallmark" in ((m.get("premiere") or {}).get("where") or "").lower() or "hallmark" in (m.get("vibes") or [])


def is_gaf_movie(m: dict) -> bool:
    return network_key((m.get("premiere") or {}).get("where") or "") == "gaf" or "gaf" in (m.get("vibes") or [])


def from_research(rows: list[dict], movies: list[dict], days: list[date], keys: tuple[str, ...] = HALLMARK_KEYS) -> list[dict]:
    """Research schedule rows on one of `keys`' channels in the window -> airing rows (the /on-tv/ shape)."""
    by_tmdb = {m["tmdb_id"]: m for m in movies}
    idx = {"hallmark": air.title_index([m for m in movies if is_hallmark_movie(m)]),
           "gaf": air.title_index([m for m in movies if is_gaf_movie(m)])}
    first, last = days[0].isoformat(), days[-1].isoformat()
    out = []
    for r in rows:
        key = network_key(r.get("channel") or "")
        if key not in keys or not r.get("date") or not (first <= r["date"] <= last):
            continue
        d = date.fromisoformat(r["date"])
        tbc = not r.get("time_et")
        hh, mm = (int(v) for v in (r.get("time_et") or "20:00").split(":"))
        start = datetime(d.year, d.month, d.day, hh, mm, tzinfo=air.ET)
        m = by_tmdb.get(r.get("tmdb_id"))
        if not m and not r.get("tmdb_id"):
            m, _ = air.match([r["title"]], idx["gaf" if key == "gaf" else "hallmark"], year=r.get("year"),
                             network=r.get("channel"))
        a = air.airing(m, label(key), start, SLOT_MINUTES, "research", tbc=tbc, premiere=bool(r.get("premiere")),
                       url=r.get("source"))
        out.append(a if m else {**a, "title": r["title"]})
    return out


def fit_ends(rows: list[dict]) -> None:
    """End each slot where the next one on the same channel starts (Hallmark slots are back to back)."""
    by_ch: dict[str, list[dict]] = {}
    for a in rows:
        if not a["tbc"]:
            by_ch.setdefault(a["network"], []).append(a)
    for xs in by_ch.values():
        xs.sort(key=lambda a: a["start"])
        for a, b in zip(xs, xs[1:]):
            gap = (datetime.fromisoformat(b["start"][:-1]) - datetime.fromisoformat(a["start"][:-1])).total_seconds() / 60
            if 0 < gap <= MAX_SLOT:
                a["end"] = b["start"]


def schedule(movies: list[dict], tv_now: dict, research: dict, today: date,
             keys: tuple[str, ...] = HALLMARK_KEYS) -> list[dict]:
    """Airings on `keys`' channels (Hallmark's by default) from today through the 14-day window, one row per
    showing, research and airings.json merged (a showing both list keeps both sources and URLs)."""
    days = air.window(today)
    rows = from_research(research.get("airings", []), movies, days, keys)
    first, last = days[0].isoformat(), days[-1].isoformat()
    for a in tv_now.get("airings", []):
        key = network_key(a["network"])
        if key not in keys or not (first <= a["et"][:10] <= last):
            continue
        a = {**a, "network": label(key)}
        twin = next((r for r in rows if (r["movie"] or air.norm(r["title"])) == (a["movie"] or air.norm(a["title"]))
                     and r["network"] == a["network"] and r["et"][:10] == a["et"][:10]
                     and abs((datetime.fromisoformat(r["start"][:-1]) - datetime.fromisoformat(a["start"][:-1])).total_seconds()) <= 90 * 60),
                    None)
        if twin is None:
            rows.append(a)
            continue
        twin["premiere"] = twin["premiere"] or a["premiere"]
        twin["sources"] = list(dict.fromkeys(twin["sources"] + a["sources"]))
        twin["urls"] = list(dict.fromkeys(twin["urls"] + a["urls"]))
        if twin["tbc"] and not a["tbc"]:
            twin.update({f: a[f] for f in ("start", "end", "et", "tbc")})
    fit_ends(rows)
    rows.sort(key=lambda a: (a["start"], ONTV_KEYS.index(network_key(a["network"])), a["title"]))
    return rows


def stream_line(m: dict | None) -> str:
    """Where to stream it: the big services, plus Hallmark+ (where most Hallmark movies stream)."""
    if not m:
        return ontv.stream_line(m)
    p = m.get("providers") or {}
    hplus = any("hallmark+" in x["name"].lower() for x in p.get("flatrate", []) + p.get("ads", []))
    keys = site.services(m)
    if not keys:
        return ontv.stream_line(m)
    names = [site.SERVICE_LABELS[k] for k in keys[:3]] + (["Hallmark+"] if hplus else [])
    more = f" +{len(keys) - 3}" if len(keys) > 3 else ""
    return f'<span class="on">Stream it: {e(", ".join(names))}{more}</span>'


def row(a: dict, m: dict | None) -> str:
    html = ontv.row(a, m).replace('<li class="air"', f'<li class="air" data-ch="{channel_key(a["network"])}"', 1)
    html = html.replace('data-track="open-movie-ontv"', 'data-track="open-movie-hallmark"', 1)
    return html.replace(ontv.stream_line(m), stream_line(m), 1)


def tonight(rows: list[dict], by_id: dict[str, dict], today: date) -> list[tuple[str, str, str]]:
    """Today's prime-time movies (8 PM ET onward): (clock, title, channel), for the intro and the description."""
    key = today.isoformat()
    out = []
    for a in rows:
        if a["et"][:10] == key and not a["tbc"] and a["et"][11:] >= "20:00":
            m = by_id.get(a["movie"])
            out.append((ontv.clock(a["et"]), m["title"] if m else a["title"], a["network"]))
    return out


def hallmark_page(movies: list[dict], tv_now: dict, research: dict, today: date) -> str:
    by_id = {m["id"]: m for m in movies}
    rows = [a for a in schedule(movies, tv_now, research, today) if a["movie"] in by_id or not a["movie"]]
    days: dict[str, list[str]] = {}
    for a in rows:
        days.setdefault(a["et"][:10], []).append(row(a, by_id.get(a["movie"])))
    sched = "".join(
        f'<section class="tv-day" data-day="{k}"><h2>{e(ontv.day_label(date.fromisoformat(k), today))}</h2>'
        f'<ol class="tvlist">{"".join(v)}</ol></section>' for k, v in sorted(days.items()))
    if not sched:
        sched = ('<p class="muted">No Hallmark Christmas movie airings are listed for the next two weeks yet. '
                 '<a href="/on-tv/">See everything on TV</a> or <a href="/best/hallmark/">stream a Hallmark movie</a>.</p>')
    zones = "".join(f'<label class="pill"><input type="radio" name="tz" value="{k}"{" checked" if k == "et" else ""}> {lab}</label>'
                    for k, lab in ontv.ZONES)
    present = [(k, lab) for k, lab in CHANNELS if any(channel_key(a["network"]) == k for a in rows)]
    chans = ""
    if len(present) > 1:   # a CSS-only filter (style.css .hm:has(...)): works with JavaScript off
        chans = ('<fieldset class="pills wrapline tz chs" aria-label="Channel"><legend class="ask">Channel</legend>'
                 '<label class="pill"><input type="radio" name="ch" value="all" checked> All</label>'
                 + "".join(f'<label class="pill"><input type="radio" name="ch" value="{k}" id="ch-{k}"> {e(lab)}</label>'
                           for k, lab in present) + "</fieldset>")
    tn = tonight(rows, by_id, today)
    tn_text = "; ".join(f"{t} {title} ({ch})" for t, title, ch in tn[:4])
    tn_html = (f'<p class="tonight"><b>Tonight ({today:%a, %b} {today.day}, Eastern):</b> '
               + "; ".join(f"{e(t)} <i>{e(title)}</i> on {e(ch)}" for t, title, ch in tn[:4]) + ".</p>") if tn else ""
    n_movies = len({a["movie"] or a["title"] for a in rows})
    names = [lab for _, lab in present] or ["Hallmark Channel"]
    on_ch = names[0] if len(names) == 1 else ", ".join(names[:-1]) + " and " + names[-1]
    coverage = coverage_note(rows)
    body = f"""<main class="ontv hm">
<section class="hero wrap t-mug">
  <h1>Hallmark Christmas movies tonight &amp; this week</h1>
  <p>The Hallmark Christmas movie schedule for the next two weeks: {len(rows)} airings of {n_movies} movies on {e(on_ch)},
  day by day, each with where to stream it if you'd rather not wait.</p>
  {tn_html}
  <fieldset class="pills wrapline tz" aria-label="Your time zone"><legend class="ask">Your time zone</legend>{zones}</fieldset>
  {chans}
  <p class="muted small tz-note">Times follow each channel's East Coast feed. West Coast feeds air at the same clock time,
  so Pacific matches Eastern; Central and Mountain watch the East feed one and two hours earlier. Check your guide if your
  provider differs.</p>
</section>
<section class="wrap now" id="now" aria-live="polite">
  <h2>{icon("live")}On Hallmark right now</h2>
  <ol class="tvlist" id="now-list"></ol>
  <div id="now-empty" hidden><p>Nothing from this schedule is on this minute.
    <span id="next-up"></span> <a href="#stream">Stream one instead ↓</a></p></div>
  <noscript><p class="muted">Turn on JavaScript to see what's on this minute. The full schedule below is in Eastern time.</p></noscript>
</section>
<section class="wrap sched" id="schedule" aria-label="Schedule">{sched}</section>
{stream_picks(movies)}
<section class="wrap prose tv-about">
  <h2>Where this schedule comes from</h2>
  <p>Titles, channels, dates and times come from Hallmark's own published schedule and day-by-day listings articles,
  read by hand and kept as plain facts with the page each came from (we never scrape TV networks' websites).
  Hallmark Channel premieres are also cross-checked against <a href="https://www.tvmaze.com" rel="noopener">TVmaze</a>
  (shared under <a href="https://creativecommons.org/licenses/by-sa/4.0/" rel="noopener">CC BY-SA 4.0</a>).
  Each movie links to its page here, matched by its TMDB id.</p>
  <p>What's missing: {e(coverage)} Days that aren't published yet or weren't readable when we checked are left out
  rather than guessed. Hallmark shuffles slots, so check your guide.
  For every channel, see <a href="/on-tv/">Christmas movies on TV right now</a>; for the best Hallmark movies ranked,
  see <a href="/best/hallmark/">the best Hallmark Christmas movies</a>.</p>
</section>
</main>"""
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{site.BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": "Christmas movies on TV", "item": f"{site.BASE_URL}/on-tv/"},
        {"@type": "ListItem", "position": 3, "name": "Hallmark tonight", "item": f"{site.BASE_URL}/hallmark/"}]}
    desc = ("Hallmark Christmas movies on TV tonight and this week: the day-by-day Hallmark Channel and Hallmark Mystery "
            "schedule in your time zone, with where to stream each one.")
    if tn_text:
        desc = site.clip(f"Tonight on Hallmark: {tn_text}. The full two-week Hallmark Christmas movie schedule, "
                         "with where to stream each one.")
    return site.page("Hallmark Christmas Movies Tonight & This Week (Schedule) · North Pole Picks", desc,
                     "/hallmark/", body, jsonld=crumbs,
                     scripts=f'<script src="{site.asset("ontv.js")}" defer></script>')


def coverage_note(rows: list[dict], channels: tuple[tuple[str, str], ...] = CHANNELS) -> str:
    """'Listed so far: Hallmark Channel 12 days (through Dec 20), Hallmark Mystery 8 days (through Dec 15).
    No Hallmark Family schedule found yet.'"""
    parts, missing = [], []
    for k, lab in channels:
        ds = sorted({a["et"][:10] for a in rows if network_key(a["network"]) == k})
        if not ds:
            missing.append(lab)
            continue
        last = date.fromisoformat(ds[-1])
        parts.append(f"{lab} {len(ds)} {'day' if len(ds) == 1 else 'days'} (through {last:%b} {last.day})")
    out = f"Listed so far: {', '.join(parts)}." if parts else ""
    if missing:
        out += f" No {' or '.join(missing)} schedule found yet."
    return out.strip()


def stream_picks(movies: list[dict], n: int = 12) -> str:
    """For when nothing's on: the best-scored Hallmark movies you can stream right now."""
    picks = [m for m in movies if "hallmark" in (m.get("vibes") or []) and site.services(m)][:n]
    if not picks:
        return ""
    return (f'<section class="wrap alike" id="stream"><h2>{icon("tv")}Or stream a Hallmark movie now</h2>'
            f'<p class="muted">The best-scored Hallmark Christmas movies you can start this minute. '
            f'<a href="/best/hallmark/">All Hallmark Christmas movies, ranked →</a></p>'
            f'<div class="grid row">{"".join(site.card(m, "open-movie-hallmark-stream") for m in picks)}</div></section>')
