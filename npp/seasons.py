"""New releases by Christmas season: what's coming, what just came out, and every past year.

Nothing here is hard-coded to a year. The site always shows the *current* season at /new/ and
keeps a rolling archive at /new/<year>/, so the page turns into "New for 2027" next summer
without anyone touching the code:

- The season flips on SEASON_STARTS (July 1). Christmas-in-July premieres count toward the
  coming season, and in February /new/ still shows the Christmas that just happened.
- A movie belongs to the calendar year of its US premiere (see catalog._premiere), falling
  back to TMDB's release_date for records fetched before premieres were tracked.
- "Today" is US Eastern time: the site is built around 4 AM ET, and a movie premiering at
  8 PM tonight is still upcoming, not "out now".

Pure functions on plain records, so tests pin the behaviour down and other lists
(a "25 Days of Picks" calendar, a TikTok "this week" export) can reuse them.
"""
from __future__ import annotations

from datetime import date, datetime, timedelta, timezone

from . import score

SEASON_STARTS = 7        # month the new Christmas season begins
ARCHIVE_YEARS = 5        # past seasons kept as /new/<year>/ pages (a rolling window)
MIN_ARCHIVE = 8          # a past season needs this many movies to get its own page


def today_us() -> date:
    """Today's date in US Eastern time, with a fixed-offset fallback if tz data is missing."""
    try:
        from zoneinfo import ZoneInfo
        return datetime.now(ZoneInfo("America/New_York")).date()
    except Exception:  # no system tz database: EST is close enough for a date
        return datetime.now(timezone(timedelta(hours=-5))).date()


def current_season(today: date) -> int:
    return today.year if today.month >= SEASON_STARTS else today.year - 1


def late_premiere(m: dict) -> bool:
    """TMDB's "first US release" is years after the movie came out: an anniversary screening or a digital
    re-release (White Christmas, 1954, back in theaters Dec 2024), not a debut. One year of slack covers
    films that open abroad late in a year and in the US the next."""
    raw, year = (m.get("premiere") or {}).get("date") or "", m.get("year")
    return bool(year and raw[:4].isdigit() and int(raw[:4]) > year + 1)


def premiere_date(m: dict) -> date | None:
    raw = (m.get("premiere") or {}).get("date") if not late_premiere(m) else None
    raw = raw or m.get("release_date")
    try:
        return date.fromisoformat(raw[:10]) if raw else None
    except ValueError:
        return None


def season_of(m: dict) -> int | None:
    d = premiere_date(m)
    return d.year if d else None


def premiere_label(m: dict, today: date) -> str:
    """'Dec 10 · Netflix', 'Dec 4 · In theaters', 'Nov 14' — the date line on a new-release card.

    Always a real date, never "Today"/"Tomorrow": the page is static and built once a day, so a
    relative word would be wrong for anyone reading it the next day before the next build."""
    d = premiere_date(m)
    if d is None:
        return ""
    when = f"{d:%b} {d.day}"
    if d.year != today.year:
        when += f", {d.year}"
    p = m.get("premiere") or {}
    where = p.get("where") or ("In theaters" if p.get("how") == "theaters" else None)
    return f"{when} · {where}" if where else when


THEATER_RUN = 75   # days a wide theatrical release usually stays in theaters before it's only on rent/stream


def in_theaters(m: dict, today: date) -> str | None:
    """"now" while a theatrical premiere is plausibly still playing, "soon" before it opens, else None.

    "Now" = opened in the last THEATER_RUN days, its US digital release (TMDB type 4) hasn't happened yet,
    and no US service streams, rents or sells it. Once it's on rent/stream we say that instead, because
    a limited release that has gone digital is no longer something to find in theaters."""
    p = m.get("premiere") or {}
    d = premiere_date(m)
    if p.get("how") != "theaters" or d is None:
        return None
    if d > today:
        return "soon"
    pv = m.get("providers") or {}
    if any(pv.get(k) for k in ("flatrate", "free", "ads", "rent", "buy")):
        return None
    if p.get("digital") and p["digital"] <= today.isoformat():
        return None
    return "now" if (today - d).days <= THEATER_RUN else None


def premiere_sentence(m: dict, today: date) -> str:
    """'Premiered Nov 14, 2026 on Hallmark Channel.' for movie pages; '' when it's not a recent release."""
    d = premiere_date(m)
    if d is None or season_of(m) is None or season_of(m) < current_season(today) - 1:
        return ""
    p = m.get("premiere") or {}
    verb = "Premieres" if d >= today else "Premiered"
    how = {"tv": "on TV", "streaming": "on streaming", "theaters": "in theaters", "video": "on video"}.get(p.get("how"), "")
    where = f"on {p['where']}" if p.get("where") else how
    return f"{verb} {d:%b} {d.day}, {d.year}{' ' + where if where else ''}".rstrip(".") + "."   # "on Disney Jr." has its own


def then_debut(m: dict) -> dict | None:
    """The second US debut, when a movie reached streaming and TV a few days apart: {"date", "how", "where"}.
    Hand-entered from the network's own page (curation facts, premiere "then"); TMDB keeps one debut only."""
    t = (m.get("premiere") or {}).get("then")
    return t if isinstance(t, dict) and t.get("how") in ("tv", "streaming") and t.get("where") and t.get("date") else None


def then_sentence(m: dict) -> str:
    """'TV premiere Dec 6, 2026 on Great American Family.' or 'Streaming from Dec 13, 2026 on Hallmark+.'
    Reads the same before and after the day. '' when the movie has one debut."""
    t = then_debut(m)
    if not t:
        return ""
    try:
        d = date.fromisoformat(t["date"][:10])
    except ValueError:
        return ""
    lead = "TV premiere" if t["how"] == "tv" else "Streaming from"
    return f"{lead} {d:%b} {d.day}, {d.year} on {t['where']}".rstrip(".") + "."


def us_relevant(m: dict) -> bool:
    """Release lists are for US viewers: keep a movie that debuted in the US, streams in the US, or
    is in English. A German TV movie with no US release stays in the catalog, just off /new/.
    Records fetched before `premiere`/`lang` existed have neither field and are kept."""
    if "premiere" not in m and "lang" not in m:
        return True
    p = m.get("providers") or {}
    return bool(m.get("premiere") or m.get("lang") == "en"
                or any(p.get(k) for k in ("flatrate", "free", "ads", "rent", "buy")))


def split_season(movies: list[dict], season: int, today: date) -> tuple[list[dict], list[dict]]:
    """(upcoming soonest first, out newest first) for one season. Today's premieres are upcoming."""
    mine = [m for m in movies if season_of(m) == season and us_relevant(m)]
    upcoming = sorted((m for m in mine if premiere_date(m) >= today), key=lambda m: (premiere_date(m), m["title"]))
    out = sorted((m for m in mine if premiere_date(m) < today), key=lambda m: (premiere_date(m), m["title"]), reverse=True)
    return upcoming, out


def best_of(movies: list[dict], season: int) -> list[dict]:
    """A finished season, best first. Low-confidence scores rank after real ones, so a movie with
    three votes can't sit on top of a year just because the prior pulled it to the middle."""
    def key(m):
        s = m.get("score") or {}
        trusted = s.get("confidence") in ("high", "medium")
        return (trusted, s.get("picks") or -1, m.get("popularity") or 0)
    return sorted((m for m in movies if season_of(m) == season and us_relevant(m)), key=key, reverse=True)


def archive_seasons(movies: list[dict], today: date) -> list[int]:
    """Past seasons that get a /new/<year>/ page: the last ARCHIVE_YEARS with enough movies."""
    cur = current_season(today)
    counts: dict[int, int] = {}
    for m in movies:
        if (y := season_of(m)) is not None:
            counts[y] = counts.get(y, 0) + 1
    return [y for y in range(cur - 1, cur - 1 - ARCHIVE_YEARS, -1) if counts.get(y, 0) >= MIN_ARCHIVE]


def placed(m: dict) -> bool:
    """Enough proof that an upcoming title is real and findable: an IMDb id, or a named network or platform.
    The home page's "coming soon" cards need this (Gemini QA, Dec 6: a title with neither, like the
    first A GRCmas Carol record, shouldn't be promoted). /new/ still lists everything."""
    return bool(m.get("imdb_id") or (m.get("premiere") or {}).get("where") or m.get("broadcaster"))


def watchable_somewhere(m: dict) -> bool:
    p = m.get("providers") or {}
    return any(p.get(k) for k in ("flatrate", "free", "ads", "rent", "buy"))


def unplaced_streaming(m: dict) -> bool:
    """A streaming premiere we can't point anyone to: no named platform and no US provider at all."""
    p = m.get("premiere") or {}
    return p.get("how") == "streaming" and not p.get("where") and not watchable_somewhere(m)


def is_new(m: dict, today: date) -> bool:
    """The "New" tag: the movie premiered (or premieres) in the current season, by its US premiere date.
    Until Dec 8, 2026 "New" meant "no Picks Score yet", so a 2021 movie with few ratings was tagged New on
    /new/2021/ (Brent spotted it). New is now only about the release; a missing score is unscored()."""
    return season_of(m) == current_season(today)


def unscored(m: dict) -> bool:
    """No Picks Score: not enough ratings from our licensed sources. Labelled "Not scored yet" everywhere."""
    return (m.get("score") or {}).get("picks") is None


def few_ratings(m: dict) -> bool:
    """It has a Picks Score, but too few ratings behind it to print the number (score.enough_ratings).
    Labelled "Not enough ratings yet" wherever the number would have been."""
    return not unscored(m) and not score.enough_ratings(m.get("ratings"))
