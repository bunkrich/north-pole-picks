"""This season's new releases (/new/) and the past-season archive (/new/<year>/), with streaming moves."""
from __future__ import annotations

from datetime import date

from . import changes, seasons
from .layout import LEAVING_CREDIT, SERVICE_LABELS, UNSCORED_LABEL, card, e, item_list, page, release_card, short_date
from .icons import icon


def season_nav(current: int, archive: list[int], here: int) -> str:
    years = [current, *archive]
    if len(years) < 2:
        return ""
    links = "".join(f'<a class="pill" aria-current="{"page" if y == here else "false"}" '
                    f'href="{"/new/" if y == current else f"/new/{y}/"}">{y}</a>' for y in years)
    return f'<nav class="pills seasons" aria-label="Seasons">{links}</nav>'


HOW_FILTERS = [("all", "All"), ("theaters", "🎟️ Theaters"), ("tv", "📺 TV"), ("streaming", "🍿 Streaming")]


def how_filter(movies: list[dict]) -> str:
    """No-JavaScript filter chips for release lists: radio buttons + CSS (:has) hide the other cards."""
    present = {(m.get("premiere") or {}).get("how") for m in movies} | {(seasons.then_debut(m) or {}).get("how") for m in movies}
    opts = [(k, label) for k, label in HOW_FILTERS if k == "all" or k in present]
    if len(opts) < 3:   # "All" plus one kind isn't a choice
        return ""
    return ('<fieldset class="howf pills"><legend class="vh">Show premieres</legend>' + "".join(
        f'<input type="radio" name="how" id="how-{k}" value="{k}"{" checked" if k == "all" else ""}>'
        f'<label class="pill" for="how-{k}" data-track="new-filter-{k}">{label}</label>' for k, label in opts) + '</fieldset>')


def moves_section(events: list[dict], by_tmdb: dict[int, dict], n: int = 30) -> str:
    """/new/: movies that just arrived on or left a big streaming service, from our own daily data."""
    rows = [(x, by_tmdb[x["tmdb_id"]]) for x in events if x["tmdb_id"] in by_tmdb][:n]
    if not rows:
        return ""
    items = "".join(
        f'<li class="{e(x["change"])}"><span class="muted">{short_date(x["date"])}</span> '
        f'<a href="/movie/{e(m["id"])}/" data-track="open-streaming-change">{e(m["title"])}</a> '
        f'{"arrived on" if x["change"] == "added" else "left"} {e(SERVICE_LABELS.get(x["service"], x["service"]))}</li>'
        for x, m in rows)
    return (f'<section class="wrap"><h2>{icon("tv")}Just added &amp; just left streaming</h2><p class="muted small">What changed on '
            f'Netflix, Prime Video, Disney+, Hulu, Max, Peacock, Paramount+, AMC+ and Apple TV in the last '
            f'{changes.SHOW_DAYS} days, from our daily US check (data from JustWatch). We only see a change once it happens, '
            f'so this isn\'t a "leaving soon" list.</p><ul class="moves list">{items}</ul></section>')


def leaving_section(items: list[dict], by_tmdb: dict[int, dict], n: int = 40) -> str:
    """/new/: movies scheduled to leave a big streaming service soon, soonest first."""
    rows = [(x, by_tmdb[x["tmdb_id"]]) for x in items if x["tmdb_id"] in by_tmdb][:n]
    if not rows:
        return ""
    items_html = "".join(
        f'<li class="leaving"><span class="muted">{short_date(x["date"])}</span> '
        f'<a href="/movie/{e(m["id"])}/" data-track="open-leaving">{e(m["title"])}</a> '
        f'leaves {e(SERVICE_LABELS.get(x["service"], x["service"]))}</li>'
        for x, m in rows)
    checked = f' Checked {short_date(rows[0][0]["checked"])}.' if rows[0][0].get("checked") else ""
    return (f'<section class="wrap" id="leaving"><h2>{icon("clock")}Leaving streaming soon</h2><p class="muted small">Christmas movies '
            f'scheduled to leave a major US streaming service in the next few weeks, soonest first. Services sometimes '
            f'change plans, so check before you count on it.{checked} {LEAVING_CREDIT}</p>'
            f'<ul class="moves list">{items_html}</ul></section>')


def new_page(movies: list[dict], today: date, archive: list[int], moves: list[dict] | None = None,
             gone: list[dict] | None = None) -> str:
    """/new/: this season. Upcoming (soonest first) on top, then everything out so far (newest first)."""
    season = seasons.current_season(today)
    upcoming, out = seasons.split_season(movies, season, today)
    grid = lambda ms: f'<div class="grid">{"".join(release_card(m, today) for m in ms)}</div>'
    soon = (f'<section class="wrap"><h2>{icon("calendar")}Coming up</h2><p class="muted small">Premiere dates are US dates. '
            f'TV movies usually air at 8 PM on the network and stream later.</p>{grid(upcoming)}</section>' if upcoming else "")
    now = (f'<section class="wrap"><h2>{icon("play")}Out now</h2><p class="muted small">Newest first. Movies that say <b>{UNSCORED_LABEL}</b> '
           f'don\'t have enough ratings for a Picks Score yet.</p>{grid(out)}</section>' if out else "")
    empty = "" if upcoming or out else f'<section class="wrap"><p class="muted">No {season} Christmas movies announced yet. Check back soon.</p></section>'
    total = len(upcoming) + len(out)
    body = f"""<main>
<section class="hero wrap t-gift">
  <h1>New Christmas movies {season}</h1>
  <p>Every new Christmas movie this season, from Hallmark, Lifetime and Netflix to theaters: {total} so far,
  {len(upcoming)} still to come. Each one shows when it premieres and where to stream it.</p>
  {season_nav(season, archive, season)}
  {how_filter(upcoming + out)}
</section>
{soon}{now}{empty}
{leaving_section(gone or [], {m["tmdb_id"]: m for m in movies})}
{moves_section(moves or [], {m["tmdb_id"]: m for m in movies})}
</main>"""
    title = f"New Christmas Movies {season}: Premieres & Where to Watch"
    desc = (f"All {total} new Christmas movies of {season}: premiere dates for what's coming, "
            f"and where to stream the ones already out.")
    return page(title, desc, "/new/", body, jsonld=item_list(upcoming + out, f"New Christmas movies {season}"))


def season_page(movies: list[dict], season: int, current: int, archive: list[int]) -> str:
    """/new/<year>/: a finished season, best first."""
    ranked = seasons.best_of(movies, season)
    grid = "".join(card(m, "open-new-archive") for m in ranked)
    body = f"""<main>
<section class="hero wrap t-gift">
  <h1>Best new Christmas movies of {season}</h1>
  <p>All {len(ranked)} Christmas movies that premiered in {season}, ranked by Picks Score. Movies that say <b>{UNSCORED_LABEL}</b>
  don't have enough ratings for a Picks Score yet, so they're listed after the rest.</p>
  {season_nav(current, archive, season)}
</section>
<section class="wrap"><div class="grid">{grid}</div></section>
</main>"""
    return page(f"Best New Christmas Movies of {season}, Ranked · North Pole Picks",
                f"Every Christmas movie released in {season}, ranked, with where to stream each one.",
                f"/new/{season}/", body, jsonld=item_list(ranked, f"Christmas movies of {season}"))
