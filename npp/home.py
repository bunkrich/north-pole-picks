"""The home page (/): the browse grid, the "new this season" strip and the filters app.js works on."""
from __future__ import annotations

import json
from datetime import date

from . import seasons
from .layout import (
    BASE_URL, NOSCRIPT_CSS, ORIGIN_TAGS, QUICK_PICKS, SERVICE_LABELS, SLIDERS_ICON, VIBE_LABELS, VIBE_ROWS, asset,
    card, e, hot, item_list, page, release_card, services,
)
from .list_pages import browse_links


# The browse page server-renders this many top cards (fast first paint, works without JavaScript);
# app.js draws the rest from /movies.json, which it fetches on first use (search, filters, or scrolling near the end).
SSR_CARDS = 120


STRIP_SOON = 4


def new_strip(movies: list[dict], today: date, n: int = 12) -> str:
    """Home page row: the newest arrivals you can watch now, then what's premiering next."""
    season = seasons.current_season(today)
    upcoming, out = seasons.split_season(movies, season, today)
    # What you can watch now leads (newest first), then up to 4 coming soon (soonest first).
    # Cards with a real poster go ahead of placeholders, so the row doesn't open on blank art.
    out = sorted(out, key=lambda m: not m.get("poster"))   # stable: keeps newest-first within each group
    soon = sorted([m for m in upcoming if seasons.placed(m)][:STRIP_SOON], key=lambda m: not m.get("poster"))
    picks = out[:n - len(soon)] + soon
    if not picks:
        return ""
    return (f'<section class="wrap alike newstrip"><h2><a href="/new/">🆕 New for {season}</a></h2>'
            f'<p class="muted small">{len(upcoming) + len(out)} new Christmas movies this season. '
            f'<a href="/new/" data-track="open-new-page">See them all →</a></p>'
            f'<div class="grid row">{"".join(release_card(m, today, "open-new-strip") for m in picks)}</div></section>')


def index_page(movies: list[dict], updated: str, today: date | None = None) -> str:
    # Discovery first: the home page opens on what's popular; "Picks Score" is one of the sort options.
    main = [m for m in movies if not m.get("secretly")]
    hero = f"""<h1>Every Christmas movie, ranked.</h1>
  <p>{len(main):,} movies, one Picks Score, and where to stream each one in the US. Updated {e(updated)}.</p>
  <a class="cta" href="/match/" data-track="match-cta"><span class="cta-q">Not sure what to watch? </span><b>Take the Matchmaker quiz</b> ›</a>"""
    site_ld = {"@context": "https://schema.org", "@type": "WebSite", "name": "North Pole Picks", "url": f"{BASE_URL}/",
               "description": "Every Christmas movie, one score, and where to watch it."}
    return browse_page(
        movies, path="/", hero=hero, strip=new_strip(movies, today or seasons.today_us()), footer=browse_links(movies),
        title="North Pole Picks: Best Christmas Movies + Where to Stream",
        desc=(f"All {len(main)} Christmas movies ranked by one score from audiences and critics, with where to stream "
              "each in the US: Netflix, Prime Video, Hulu, Disney+ and more."),
        list_name="Best Christmas movies", extra_ld=[site_ld])


def browse_page(movies: list[dict], *, path: str, hero: str, title: str, desc: str, list_name: str,
                strip: str = "", footer: str = "", data_src: str = "/movies.json", noun: str = "movies",
                extra_ld: list[dict] | None = None) -> str:
    """The search + filters + grid page: the home page, and each holiday's page (/thanksgiving/, /hanukkah/).
    Only the filters some movie on the page has are offered. app.js reads the catalog from data-src."""
    main = sorted((m for m in movies if not m.get("secretly")), key=hot, reverse=True)
    secret = sorted((m for m in movies if m.get("secretly")), key=hot, reverse=True)
    present = {v for m in movies for v in m["vibes"]}
    have = {k for m in movies for k in services(m)}
    def vibe_pills(tags) -> str:
        return "".join(f'<button class="pill" type="button" aria-pressed="false" data-vibe="{v}">{e(VIBE_LABELS[v])}</button>'
                       for v in tags if v in present)
    origins = [v for v in VIBE_ROWS[0][1] if v in ORIGIN_TAGS]
    styles = [v for v in VIBE_ROWS[0][1] if v not in ORIGIN_TAGS]
    svc_pills = '<button class="pill svc" type="button" aria-pressed="true" data-svc="">Anywhere</button>' + "".join(
        f'<button class="pill svc" type="button" aria-pressed="false" data-svc="{k}">{e(label)}</button>'
        for k, label in SERVICE_LABELS.items() if k in have)

    def dropdown(key: str, label: str, inner: str, long: str = "") -> str:
        more = f'<span class="dd-long">{e(long)}</span>' if long else ""
        return (f'<details class="dd" data-dd="{key}"><summary><span class="dd-l">{e(label)}{more}</span>'
                f'<span class="n" aria-hidden="true"></span></summary><div class="dd-body">{inner}</div></details>')
    panel = "".join([
        dropdown("svc", "Streaming", '<p class="dd-note">Pick all you have. We remember them on this device.</p>'
                 f'<div class="pills wrapline svcs" role="group" aria-label="Streaming services">{svc_pills}</div>'),
        dropdown("type", "Type", f'<p class="dd-h">Where it premiered</p><div class="pills wrapline vibes" role="group" '
                 f'aria-label="Where it premiered">{vibe_pills(origins)}</div><p class="dd-h">Genre and style</p>'
                 f'<div class="pills wrapline vibes" role="group" aria-label="Genre and style">{vibe_pills(styles)}</div>'),
        dropdown("mood", "Mood", f'<div class="pills wrapline vibes" role="group" aria-label="Mood and who is watching">'
                 f'{vibe_pills(VIBE_ROWS[1][1])}</div>', " & who's watching"),
        dropdown("story", "Story", f'<div class="pills wrapline vibes" role="group" aria-label="What happens">'
                 f'{vibe_pills(VIBE_ROWS[2][1])}</div>'),
    ])
    quick = vibe_pills(QUICK_PICKS)
    secret_cards = "".join(card(m) for m in secret)
    secret_html = ('<section id="secretly" class="wrap secretly">\n  <h2>🎁 Secretly Christmas</h2>\n'
                   '  <p class="muted">Great movies that happen at Christmas but aren\'t really about it. Yes, Die Hard is here. '
                   'Argue amongst yourselves.</p>\n'
                   f'  <div class="grid" id="grid-secretly">{secret_cards}</div>\n</section>') if secret else ""
    body = f"""<main>
<section class="hero wrap">
  {hero}
</section>
<section id="browse" class="wrap finder">
  <div class="fbar">
    <input id="q" type="search" placeholder="Search {len(main):,} {e(noun)}" aria-label="Search movies" autocomplete="off">
    <button class="fbtn ftoggle" id="ftoggle" type="button" aria-expanded="false" aria-controls="fpanel">{SLIDERS_ICON}Filters<span class="n" id="fcount" hidden></span></button>
    <div class="fpanel" id="fpanel" aria-label="Filters">
      <div class="fhead"><h2>Filters</h2><button class="linkbtn" type="button" data-clear>Clear all</button>
        <button class="fclose" id="fclose" type="button" aria-label="Close filters">×</button></div>
      <div class="fbody">{panel}</div>
      <div class="ffoot"><button class="btn fshow" id="fshow" type="button">Show movies</button></div>
    </div>
    <label class="sortby"><span>Sort</span><select id="sort"><option value="popular">Most popular</option><option value="picks">Picks Score</option>
      <option value="new">Newest</option><option value="old">Oldest</option><option value="az">A–Z</option></select></label>
  </div>
  <div class="fscrim" id="fscrim" hidden></div>
  <div class="quick"><span class="qlabel" id="quick-label">Quick picks</span>
    <div class="pills vibes" role="group" aria-labelledby="quick-label">{quick}</div></div>
  <div class="active" id="active" aria-label="Filters in use" hidden></div>
</section>
{strip}
<section class="wrap results" aria-label="Movies">
  <div class="countrow"><p class="count" id="count" aria-live="polite">{len(main):,} movies</p>
  {f'<a class="jump" href="#secretly" data-track="jump-secretly">🎁 Secretly Christmas ({len(secret)}) ↓</a>' if secret else ""}
</div>
  <div class="grid" id="grid" data-src="{e(data_src)}" data-total="{len(main)}" data-svc-labels="{e(json.dumps(SERVICE_LABELS))}">{"".join(card(m) for m in main[:SSR_CARDS])}</div>
  {f'<noscript><p class="muted">Showing the top {SSR_CARDS}. Turn on JavaScript to browse all {len(main)}.</p></noscript>' if len(main) > SSR_CARDS else ""}
</section>
{secret_html}
{footer}
</main>"""
    return page(title, desc, path, body,
                scripts=f'<script src="{asset("search.js")}" defer></script><script src="{asset("app.js")}" defer></script>',
                head=NOSCRIPT_CSS, jsonld=[*(extra_ld or []), item_list(main, list_name)])
