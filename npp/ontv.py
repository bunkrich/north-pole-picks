"""/on-tv/: Christmas movies on TV right now and over the next two weeks.

Built from data/airings.json (npp/airings.py). The page is static and rebuilt with every data
commit, but "right now" changes by the minute, so site/ontv.js works out what's on from each
row's times and the visitor's time zone. With JavaScript off it is a plain day-by-day schedule
in Eastern time.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta

from . import airings as air
from . import site

e = site.e
ZONES = (("et", "Eastern"), ("ct", "Central"), ("mt", "Mountain"), ("pt", "Pacific"))


def clock(et: str) -> str:
    """'2026-12-06T20:00' -> '8:00 PM'."""
    t = datetime.fromisoformat(et)
    return f"{t.hour % 12 or 12}:{t.minute:02d} {'AM' if t.hour < 12 else 'PM'}"


def day_label(d: date, today: date) -> str:
    if d == today:
        return f"Today · {d:%A, %b} {d.day}"
    if d == today + timedelta(days=1):
        return f"Tomorrow · {d:%A, %b} {d.day}"
    return f"{d:%A, %b} {d.day}"


def stream_line(m: dict | None) -> str:
    if not m:
        return '<span class="muted">Not in our guide yet</span>'
    keys = site.services(m)
    if not keys:
        other = site.other_service(m)   # Hallmark+, MGM+...: a subscription, just not one of the big nine
        return (f'<span class="on">Stream it: {e(other)}</span>' if other
                else '<span class="muted">Not streaming on a subscription right now</span>')
    names = [site.SERVICE_LABELS[k] for k in keys[:3]]
    more = f" +{len(keys) - 3}" if len(keys) > 3 else ""
    return f'<span class="on">Stream it: {e(", ".join(names))}{more}</span>'


def row(a: dict, m: dict | None) -> str:
    """One airing. data-* carry the East feed's UTC times; ontv.js shifts them for other zones."""
    title = m["title"] if m else a["title"]
    when = "Time TBC" if a["tbc"] else clock(a["et"])
    if m and m.get("poster"):
        pth = e(m["poster"])
        art = (f'<img class="poster" src="{site.IMG}/w154{pth}" srcset="{site.IMG}/w92{pth} 92w, {site.IMG}/w154{pth} 154w, '
               f'{site.IMG}/w185{pth} 185w" sizes="72px" width="154" height="231" alt="" loading="lazy" decoding="async">')
    else:
        art = site.placeholder(title, m.get("year") if m else None, m["id"] if m else title)
    head = (f'<a href="/movie/{e(m["id"])}/" data-track="open-movie-ontv" data-movie="{e(m["id"])}">{e(title)}</a>'
            if m else e(title))
    score = (m.get("score") or {}).get("picks") if m else None
    tags = ""
    if a.get("premiere"):
        tags += '<span class="bdg prem">Premiere</span>'
    if score is not None:
        tags += f'<span class="bdg sc" title="Picks Score">{score}</span>'
    yr = f" <small>({e(m['year'])})</small>" if m and m.get("year") else ""
    return (f'<li class="air" data-start="{e(a["start"])}" data-end="{e(a["end"])}" data-et="{e(a["et"])}"'
            f'{" data-tbc" if a["tbc"] else ""}>'
            f'<time class="when" datetime="{e(a["start"])}">{when}</time>'
            f'<div class="tv-art">{art}</div>'
            f'<div class="what"><h3>{head}{yr}</h3>'
            f'<p class="net">{e(a["network"])} {tags}</p>{stream_line(m)}</div></li>')


def streaming_picks(movies: list[dict], n: int = 12) -> str:
    """For when nothing's on: the best-scored movies on the big services and free ones."""
    picks = [m for m in movies if not m.get("secretly") and site.services(m)][:n]
    if not picks:
        return ""
    links = " · ".join(f'<a href="{site.service_path(k)}">{e(site.SERVICE_LABELS[k])}</a>'
                       for k in ("netflix", "prime", "disney", "hulu", "max", "free"))
    return (f'<section class="wrap alike" id="stream"><h2>📺 Or stream one now</h2>'
            f'<p class="muted">The best Christmas movies you can start this minute. By service: {links}</p>'
            f'<div class="grid row">{"".join(site.card(m, "open-movie-ontv-stream") for m in picks)}</div></section>')


def ontv_page(movies: list[dict], data: dict, today: date) -> str:
    by_id = {m["id"]: m for m in movies}
    first = today.isoformat()
    rows = [a for a in data.get("airings", []) if a["et"][:10] >= first and (a["movie"] in by_id or not a["movie"])]
    days: dict[str, list[str]] = {}
    for a in rows:
        days.setdefault(a["et"][:10], []).append(row(a, by_id.get(a["movie"])))
    sched = "".join(
        f'<section class="tv-day" data-day="{k}"><h2>{e(day_label(date.fromisoformat(k), today))}</h2>'
        f'<ol class="tvlist">{"".join(v)}</ol></section>' for k, v in sorted(days.items()))
    if not sched:
        sched = ('<p class="muted">No Christmas movie airings are listed for the next two weeks yet. '
                 'Listings fill in through November and December.</p>')
    zones = "".join(f'<label class="pill"><input type="radio" name="tz" value="{k}"{" checked" if k == "et" else ""}> {label}</label>'
                    for k, label in ZONES)
    checked = data.get("generated")
    when = ""
    if checked:
        t = datetime.fromisoformat(checked.replace("Z", "+00:00")).astimezone(air.ET)
        when = f" Listings checked {t:%b} {t.day} at {clock(t.strftime('%Y-%m-%dT%H:%M'))} ET."
    n_movies = len({a["movie"] for a in rows if a["movie"]})
    body = f"""<main class="ontv">
<section class="hero wrap">
  <h1>Christmas movies on TV right now</h1>
  <p>What's on and coming up over the next two weeks: {len(rows)} airings of {n_movies} movies from our list, each with where
  to stream it if you'd rather not wait.{e(when)}</p>
  <p class="small"><a href="/hallmark/">Hallmark Christmas movies tonight &amp; this week →</a> The full Hallmark Channel and Hallmark Mystery schedule.</p>
  <fieldset class="pills wrapline tz" aria-label="Your time zone"><legend class="ask">Your time zone</legend>{zones}</fieldset>
  <p class="muted small tz-note">Times follow each channel's East Coast feed. West Coast feeds air at the same clock time,
  so Pacific matches Eastern; Central and Mountain watch the East feed one and two hours earlier. Check your guide if your
  provider differs.</p>
</section>
<section class="wrap now" id="now" aria-live="polite">
  <h2>🔴 On right now</h2>
  <ol class="tvlist" id="now-list"></ol>
  <div id="now-empty" hidden><p>Nothing from our list is on TV this minute.
    <span id="next-up"></span> <a href="#stream">Stream one instead ↓</a></p></div>
  <noscript><p class="muted">Turn on JavaScript to see what's on this minute. The full schedule below is in Eastern time.</p></noscript>
</section>
<section class="wrap sched" id="schedule" aria-label="Schedule">{sched}</section>
{streaming_picks(movies)}
<section class="wrap prose tv-about">
  <h2>Where these listings come from</h2>
  <p>We only use listings we're allowed to reuse, and we never scrape TV networks' websites. Freeform's 25 Days of Christmas
  comes from Freeform's own press schedule, typed in by hand. Hallmark premieres and holiday specials come from
  <a href="https://www.tvmaze.com" rel="noopener">TVmaze</a> (shared under
  <a href="https://creativecommons.org/licenses/by-sa/4.0/" rel="noopener">CC BY-SA 4.0</a>), and other TV premieres come
  from TMDB. Re-checked twice a day.</p>
  <p>What's missing: most reruns on Hallmark, Lifetime, AMC, Great American Family and other cable channels aren't in any free
  feed we can reuse, so if a movie isn't here it may still be on. Check your TV guide, or stream it instead.</p>
</section>
</main>"""
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{site.BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": "Christmas movies on TV", "item": f"{site.BASE_URL}/on-tv/"}]}
    return site.page("Christmas Movies on TV Right Now + Tonight · North Pole Picks",
                     "What Christmas movies are on TV right now and tonight: live and upcoming airings on Freeform, Hallmark "
                     "and more, with where to stream each one instead.",
                     "/on-tv/", body, jsonld=crumbs,
                     scripts=f'<script src="{site.asset("ontv.js")}" defer></script>')
