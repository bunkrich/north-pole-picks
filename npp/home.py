"""The home page (/): the browse grid, the "new this season" strip and the filters app.js works on."""
from __future__ import annotations

import json
from datetime import date

from . import seasons
from .layout import (
    BASE_URL, NOSCRIPT_CSS, SERVICE_LABELS, asset, card, e, finder, hot, item_list, page, release_card,
)
from .list_pages import browse_links
from .icons import icon


# The browse page server-renders this many top cards (fast first paint, works without JavaScript);
# app.js draws the rest from /movies.json, which it fetches on first use (search, filters, or scrolling near the end).
SSR_CARDS = 120


STRIP_SOON = 4

# The home hero's decoration: the toy pile (pictures in site/toys/, placed by style.css), the hanging ornament and the
# Fair Isle band. All of it is hidden from screen readers. The tiny SVG filter makes the band sway (style.css turns it
# off when the device asks for reduced motion).
HERO_TOYS = ('<div class="hero-stage" aria-hidden="true"><i class="o3 o-cane hs-cane"></i><i class="o3 o-star hs-star"></i>'
             '<i class="o3 o-santa hs-santa"></i><i class="o3 o-popcorn hs-pop"></i><i class="o3 o-gift hs-gift"></i></div>'
             '<span class="hang" aria-hidden="true"><i class="o3 o-ornament"></i></span><div class="fiband" aria-hidden="true"></div>'
             '<svg width="0" height="0" style="position:absolute" aria-hidden="true" focusable="false"><filter id="breeze" x="-4%" y="-12%" '
             'width="108%" height="124%" color-interpolation-filters="sRGB"><feTurbulence type="fractalNoise" baseFrequency="0.011 0.028" '
             'numOctaves="1" seed="3" result="a"/><feTurbulence type="fractalNoise" baseFrequency="0.011 0.028" numOctaves="1" seed="11" '
             'result="b"/><feComposite in="a" in2="b" operator="arithmetic" k1="0" k2="1" k3="0" k4="0" result="n"><animate '
             'attributeName="k2" dur="6s" values="1;0;1" repeatCount="1"/><animate attributeName="k3" dur="6s" values="0;1;0" '
             'repeatCount="1"/></feComposite><feDisplacementMap in="SourceGraphic" in2="n" scale="11" xChannelSelector="R" '
             'yChannelSelector="G"/></filter></svg>')

# Snow: a short flurry in the home hero when the page opens, then it stops (Brent, Dec 12, 2026: no "Let it snow"
# switch; snow for a few seconds on landing, then off). Pure CSS, so it also falls with JavaScript off; every flake is done
# within 5 seconds (WCAG 2.2.2) and none fall when the device asks for reduced motion. Each flake gets its own place,
# drift, speed, delay and size from its number, so the page is the same on every build.
SNOW = ('<div class="snow" aria-hidden="true">' + "".join(
    f'<i style="left:{(i * 4.3 + 1.5) % 100:.1f}%;--dx:{(-1 if i % 2 else 1) * (10 + i * 2)}px;'
    f'animation-duration:{2.9 + (i * .37) % 1.2:.2f}s;animation-delay:{(i * .29) % 1.1:.2f}s;scale:{.5 + (i % 4) * .22:.2f}"></i>'
    for i in range(26)) + "</div>")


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
    return (f'<section class="wrap alike newstrip"><h2><a href="/new/">{icon("new")}New for {season}</a></h2>'
            f'<p class="muted small">{len(upcoming) + len(out)} new Christmas movies this season. '
            f'<a href="/new/" data-track="open-new-page">See them all →</a></p>'
            f'<div class="grid row">{"".join(release_card(m, today, "open-new-strip") for m in picks)}</div></section>')


def index_page(movies: list[dict], updated: str, today: date | None = None) -> str:
    # Discovery first: the home page opens on what's popular; "Picks Score" is one of the sort options.
    main = [m for m in movies if not m.get("secretly")]
    hero = f"""<div class="hero-copy"><h1>Every Christmas movie, ranked.</h1>
  <p>{len(main):,} movies, one Picks Score, and where to stream each one in the US. Updated {e(updated)}.</p>
  <div class="hero-acts"><a class="cta" href="/match/" data-track="match-cta"><span class="cta-q">Not sure what to watch? </span><b>Take the Matchmaker quiz</b> ›</a></div></div>
  {HERO_TOYS}{SNOW}"""
    site_ld = {"@context": "https://schema.org", "@type": "WebSite", "name": "North Pole Picks", "url": f"{BASE_URL}/",
               "description": "Every Christmas movie, one score, and where to watch it."}
    return browse_page(
        movies, path="/", hero=hero, hero_cls="home", strip=new_strip(movies, today or seasons.today_us()), footer=browse_links(movies),
        title="North Pole Picks: Best Christmas Movies + Where to Stream",
        desc=(f"All {len(main)} Christmas movies ranked by one score from audiences and critics, with where to stream "
              "each in the US: Netflix, Prime Video, Hulu, Disney+ and more."),
        list_name="Best Christmas movies", extra_ld=[site_ld])


def browse_page(movies: list[dict], *, path: str, hero: str, title: str, desc: str, list_name: str,
                strip: str = "", footer: str = "", data_src: str = "/movies.json", noun: str = "movies",
                extra_ld: list[dict] | None = None, hero_cls: str = "") -> str:
    """The search + filters + grid page: the home page, and each holiday's page (/thanksgiving/, /hanukkah/).
    Only the filters some movie on the page has are offered. app.js reads the catalog from data-src."""
    main = sorted((m for m in movies if not m.get("secretly")), key=hot, reverse=True)
    secret = sorted((m for m in movies if m.get("secretly")), key=hot, reverse=True)
    secret_cards = "".join(card(m) for m in secret)
    secret_html = ('<section id="secretly" class="wrap secretly">\n  <h2>' + icon("gift") + 'Secretly Christmas</h2>\n'
                   '  <p class="muted">Great movies that happen at Christmas but aren\'t really about it. Yes, Die Hard is here. '
                   'Argue amongst yourselves.</p>\n'
                   f'  <div class="grid" id="grid-secretly">{secret_cards}</div>\n</section>') if secret else ""
    body = f"""<main>
<section class="hero wrap{f' {hero_cls}' if hero_cls else ''}">
  {hero}
</section>
{finder(movies, placeholder=f"Search {len(main):,} {noun}")}
{strip}
<section class="wrap results" aria-label="Movies">
  <h2 class="vh">The movies</h2>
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
