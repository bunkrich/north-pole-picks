"""Static site generator: data/movies.json → dist/.

No framework and no network. Every page is plain HTML that works without JavaScript
(good for speed and search engines); site/app.js layers search and filters on top.

    dist/index.html                 the browse page, server-rendered
    dist/movie/<slug>/index.html    one page per movie ("is elf on netflix" searches land here)
    dist/new/index.html             this season's new releases: upcoming + out now (npp/seasons.py)
    dist/new/<year>/index.html      past seasons, best first (a rolling archive)
    dist/movies.json                compact data for the client-side filters
    dist/sitemap.xml, robots.txt, 404.html, assets
"""
from __future__ import annotations

import hashlib
import json
import math
import re
import shutil
import unicodedata
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.parse import quote_plus

try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
except Exception:  # no tz database: fixed EST is close enough in Nov-Jan
    ET = timezone(timedelta(hours=-5))

from . import airings, catalog, changes, leaving, lists, research, seasons
from . import tags as tags_mod
from .similar import similar

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "site"
DIST = ROOT / "dist"
SETTINGS = json.loads((ROOT / "site.json").read_text())
BASE_URL = SETTINGS["base_url"]
IMG = "https://image.tmdb.org/t/p"


def asset(name: str) -> str:
    """/app.js?v=<content hash>: CSS and JS are cached for a day, so every change gets a new URL."""
    return f"/{name}?v={hashlib.sha256((SRC / name).read_bytes()).hexdigest()[:10]}"

# Categories (npp/tags.py derives them). Three rows of filters on the home page, in this order; the first row's
# "All" clears every row. Origins (Hallmark, Lifetime...) are OR-ed in the browser, everything else AND-ed.
VIBE_ROWS = (
    ("What kind?", ("comedy", "romance", "animated", "hallmark", "lifetime", "netflix-original", "gaf", "theatrical", "classic",
                    "musical", "drama", "magic", "adventure", "action", "scifi", "horror", "thriller", "mystery", "crime",
                    "history", "western", "stop-motion", "concert", "documentary", "international")),
    ("Mood and who's watching", ("cozy", "kids", "family", "date-night", "tearjerker", "spooky", "grown-ups", "short")),
    ("What happens", ("santa", "carol", "small-town", "royal", "fake-dating", "swap", "time-loop", "snowed-in",
                      "wedding", "dogs", "true-story", "sequel", "faith", "hanukkah", "lgbtq", "black-leads", "latino-leads")),
)
# Where a movie premiered: the Type dropdown lists these first. app.js ORs them (no movie is both Hallmark and Lifetime).
ORIGIN_TAGS = ("hallmark", "lifetime", "netflix-original", "gaf", "theatrical")
# The most-used filters, one tap away under the filter bar on iPad and up (phones get the Filters sheet instead).
QUICK_PICKS = ("cozy", "hallmark", "kids", "date-night", "classic", "tearjerker", "family", "short")
SLIDERS_ICON = ('<svg width="18" height="18" viewBox="0 0 24 24" fill="none" stroke="currentColor" stroke-width="2" '
                'stroke-linecap="round" aria-hidden="true"><path d="M4 6h9M17 6h3M4 12h3M11 12h9M4 18h11M19 18h1"/>'
                '<circle cx="15" cy="6" r="2"/><circle cx="9" cy="12" r="2"/><circle cx="17" cy="18" r="2"/></svg>')
# Without JavaScript the Filters button can't open the phone sheet, so the dropdowns show as an open list instead.
NOSCRIPT_CSS = ("<noscript><style>.ftoggle,.fhead,.ffoot,.quick{display:none!important}"
                "@media(max-width:700px){.fpanel{position:static!important;transform:none!important;visibility:visible!important;"
                "max-height:none!important;box-shadow:none!important;border:0!important;background:none!important}}</style></noscript>")
VIBE_LABELS = {
    "comedy": "Comedy", "romance": "Romance", "animated": "Animated", "hallmark": "Hallmark", "lifetime": "Lifetime",
    "netflix-original": "Netflix originals", "gaf": "Great American Family", "theatrical": "Theatrical releases", "classic": "Pre-1975 classics",
    "musical": "Musicals", "drama": "Drama", "magic": "Fantasy", "action": "Action", "horror": "Horror",
    "thriller": "Thrillers", "mystery": "Mysteries", "concert": "Concerts & specials", "documentary": "Documentaries",
    "cozy": "Cozy", "kids": "For kids", "family": "Family", "date-night": "Date night", "tearjerker": "Tearjerkers",
    "spooky": "Spooky", "grown-ups": "Grown-ups only", "short": "Under 40 minutes",
    "santa": "Santa", "carol": "A Christmas Carol", "small-town": "Small town", "royal": "Royal romance",
    "fake-dating": "Fake dating", "swap": "Swaps & switches", "time-loop": "Time loops & time travel",
    "snowed-in": "Snowed in & stranded", "faith": "Faith & Nativity", "lgbtq": "LGBTQ+",
    "adventure": "Adventure", "scifi": "Sci-fi", "crime": "Crime & heists", "history": "War & history",
    "western": "Westerns & ranches", "stop-motion": "Stop-motion", "international": "Non-English",
    "wedding": "Weddings", "dogs": "Dogs & pets", "true-story": "True stories", "sequel": "Sequels",
    "hanukkah": "Hanukkah & interfaith", "black-leads": "Black leads", "latino-leads": "Latino leads",
}

# Streaming services people actually pay for, as 1-tap filters. TMDB lists every channel variant
# separately ("Netflix Standard with Ads", "HBO Max Amazon Channel"...); these fold them together.
SERVICES = [  # (key, label, provider-name prefixes)
    ("netflix", "Netflix", ("netflix",)),
    ("prime", "Prime Video", ("amazon prime video",)),
    ("disney", "Disney+", ("disney plus", "disney+")),
    ("hulu", "Hulu", ("hulu",)),
    ("max", "Max", ("hbo max", "max")),
    ("peacock", "Peacock", ("peacock",)),
    ("paramount", "Paramount+", ("paramount plus", "paramount+")),
    ("amc", "AMC+", ("amc+", "amc plus")),
    ("apple", "Apple TV", ("apple tv",)),
]
SERVICE_LABELS = {k: label for k, label, _ in SERVICES} | {"free": "Free"}

# Third-party ratings allowed to appear as raw numbers on the site. Add a source here only once its
# terms (or a written grant) cover public display.
PUBLIC_RATINGS = {"tmdb"}
# How a public rating reads, best-known first: the first one a movie has goes on its card.
RATING_LABELS = {"rt": "Rotten Tomatoes", "metacritic": "Metacritic", "imdb": "IMDb", "tmdb": "TMDB"}
VOTE_SOURCES = {"imdb", "tmdb"}
CARD_MIN_VOTES = 25          # a handful of votes says nothing: no rating on the card until then
TOP_PICK_SHARE = 0.02        # the best-scored 2% (about 50 movies) wear a quiet "Top pick" tag


def public_ratings(m: dict) -> list[tuple[str, str, dict]]:
    """[(key, label, rating)] for the third-party ratings this site may display (PUBLIC_RATINGS)."""
    r = m.get("ratings") or {}
    return [(k, label, r[k]) for k, label in RATING_LABELS.items()
            if k in PUBLIC_RATINGS and (r.get(k) or {}).get("value") is not None
            and (k not in VOTE_SOURCES or (r[k].get("votes") or 0) > 0)]


def rating_text(k: str, v: dict) -> str:
    return f'{v["value"]}%' if k == "rt" else str(v["value"]) if k == "metacritic" else f'{v["value"]:.1f}'


def card_rating(m: dict) -> str:
    """'TMDB ★ 6.7' (or the best-known public source): the one rating a card has room for."""
    for k, label, v in public_ratings(m):
        if k in VOTE_SOURCES and v["votes"] < CARD_MIN_VOTES:
            continue
        return f"🍅 {rating_text(k, v)}" if k == "rt" else f"{label} ★ {rating_text(k, v)}" if k in VOTE_SOURCES \
            else f"{label} {rating_text(k, v)}"
    return ""


def mark_tiers(movies: list[dict]) -> None:
    """In memory, for the pages: m["top_pick"] for the best-scored TOP_PICK_SHARE of the main list (by rank,
    not a fixed number: without IMDb only a handful of movies score 75+), and m["hot"], the popularity the
    home page sorts by: TMDB popularity (what's trending now) blended with TMDB votes (how well known it is),
    both on a log scale, so Home Alone and this week's new Netflix hit both make the first rows."""
    main = sorted((m for m in movies if not m.get("secretly") and (m.get("score") or {}).get("picks") is not None),
                  key=lambda m: m["score"]["picks"], reverse=True)
    cut = main[max(0, round(len(main) * TOP_PICK_SHARE) - 1)]["score"]["picks"] if main else None
    votes = lambda m: ((m.get("ratings") or {}).get("tmdb") or {}).get("votes") or 0
    top_pop = math.log1p(max((m.get("popularity") or 0 for m in movies), default=0)) or 1
    top_votes = math.log1p(max((votes(m) for m in movies), default=0)) or 1
    for m in movies:
        p = (m.get("score") or {}).get("picks")
        m["top_pick"] = bool(cut is not None and p is not None and p >= cut and not m.get("secretly"))
        m["hot"] = round(500 * (math.log1p(m.get("popularity") or 0) / top_pop + math.log1p(votes(m)) / top_votes))


def hot(m: dict) -> int:
    return m.get("hot", round(m.get("popularity") or 0))


def imdb_on() -> bool:
    """IMDb ratings are used only once IMDb allows it (see catalog.IMDB_LICENSED)."""
    return "imdb" in catalog.LICENSED_RATINGS


def imdb_credit() -> str:
    """The credit line IMDb asks for, shown only while IMDb ratings are in use."""
    return ('Information courtesy of IMDb (<a href="https://www.imdb.com">https://www.imdb.com</a>). Used with permission.\n  '
            if imdb_on() else "")

e = lambda s: escape(str(s), quote=True) if s is not None else ""


# -- small view helpers -------------------------------------------------------------------------
def runtime(mins: int | None) -> str:
    if not mins:
        return ""
    h, m = divmod(mins, 60)
    return f"{h}h {m}m" if h and m else f"{h}h" if h else f"{m}m"


PLACEHOLDER_STYLES = 6  # ph-0 … ph-5 in style.css; app.js picks with the same sum-of-code-points rule


def placeholder(title: str, year: int | str | None = None, key: str | None = None) -> str:
    """Stand-in art for a movie without a poster: one of six holiday designs, fixed per movie."""
    n = sum(map(ord, str(key or title))) % PLACEHOLDER_STYLES
    label = f"{title} ({year})" if year else title
    yr = f'<span class="ph-y">{e(year)}</span>' if year else ""
    return (f'<div class="poster ph ph-{n}" role="img" aria-label="{e(label)}">'
            f'<span class="ph-t">{e(title)}</span>{yr}<span class="ph-b">North Pole Picks</span></div>')


def poster(path: str | None, title: str, size: str = "card", year: int | str | None = None, key: str | None = None) -> str:
    if not path:
        return placeholder(title, year, key)
    sizes = "(max-width:600px) 45vw, 200px" if size == "card" else "(max-width:600px) 40vw, 300px"
    loading = 'loading="lazy" decoding="async"' if size == "card" else 'fetchpriority="high"'
    return (f'<img class="poster" src="{IMG}/w342{e(path)}" srcset="{IMG}/w185{e(path)} 185w, {IMG}/w342{e(path)} 342w, '
            f'{IMG}/w500{e(path)} 500w" sizes="{sizes}" width="342" height="513" alt="{e(title)} poster" {loading}>')


def meta_line(m: dict) -> str:
    return " · ".join(x for x in (str(m["year"] or ""), runtime(m["runtime"]), m.get("certification") or "") if x)


def advisory_line(m: dict) -> str:
    """"Rated PG-13 for language and some violence.", from the US rating's descriptors (TMDB)."""
    why = [a.lower() for a in m.get("advisories") or []]
    why = ", ".join(why[:-1]) + " and " + why[-1] if len(why) > 1 else why[0]
    return f"Rated {m['certification']} for {why}." if m.get("certification") else f"Content: {why}."


def streams(m: dict) -> list[dict]:
    p = m.get("providers", {})
    return p.get("flatrate", []) + p.get("free", []) + p.get("ads", [])


# TMDB/JustWatch file some paid services under "ads" (ad-supported), next to Tubi and Pluto: Philo is a paid
# live-TV bundle and the Lifetime app needs a TV-provider login. They must never count as "Free".
PAID_IN_ADS = ("philo", "lifetime")
# Live-TV bundles (cable replacements) come last when naming a movie's subscription: "MGM+" says more than "fuboTV".
LIVE_TV = ("fubotv", "philo", "youtube tv", "sling", "directv")


def is_free(p: dict) -> bool:
    """A free-with-ads listing someone can watch without paying (not one of the big services' ad tiers)."""
    return service_key(p["name"]) is None and not p["name"].lower().strip().startswith(PAID_IN_ADS)


def service_key(name: str) -> str | None:
    n = name.lower()
    if "free with ads" in n:          # Prime Video's free tier is free, not Prime
        return None
    return next((k for k, _, prefixes in SERVICES if n.startswith(prefixes)), None)


def rent_or_buy(m: dict) -> bool:
    """No subscription or free option, but it can be rented or bought: say so instead of a blank slot."""
    p = m.get("providers") or {}
    return bool(p.get("rent") or p.get("buy"))


def services(m: dict) -> list[str]:
    """The 1-tap service keys a movie streams on, most popular first, plus "free"."""
    p = m.get("providers", {})
    keys = [k for x in p.get("flatrate", []) + p.get("ads", []) if (k := service_key(x["name"]))]
    out = [k for k, _, _ in SERVICES if k in keys]
    if p.get("free") or any(is_free(x) for x in p.get("ads", [])):
        out.append("free")
    return out


def other_service(m: dict) -> str | None:
    """A subscription outside the 9 big services (Hallmark+, Criterion Channel, MGM+, Philo...), by name, for
    movies services() has nothing for. Without it, a movie streaming on Hallmark+ was labelled "Rent or buy"."""
    p = m.get("providers") or {}
    paid = [x for x in p.get("flatrate", []) if service_key(x["name"]) is None]
    paid += [x for x in p.get("ads", []) if service_key(x["name"]) is None and not is_free(x)]
    paid.sort(key=lambda x: x["name"].lower().startswith(LIVE_TV))   # stable: keeps TMDB's order otherwise
    return group_plans(paid)[0]["name"] if paid else None


def with_year(m: dict) -> str:
    """'Elf (2003)', or just the title when the year is unknown (never 'Elf (None)')."""
    return f"{m['title']} ({m['year']})" if m.get("year") else m["title"]


NAV = (("/on-tv/", '📺 <span class="lg">On TV now</span><span class="sm">On TV</span>', ""), ("/new/", "🆕 New", ""), ("/#browse", "Browse", ' class="nb"'), ("/drinking-games/", "🍻 Games", ' aria-label="Drinking games"'),
       ("/about/", '<span class="lg">How we score</span><span class="sm">Scoring</span>', ""))


def nav(path: str) -> str:
    """The header links, with aria-current on the section you're in (styled as selected)."""
    here = lambda href: path == "/" if href == "/#browse" else path.startswith(href)
    cur = ' aria-current="page"'
    return "".join(f'<a href="{href}"{extra}{cur if here(href) else ""}>{label}</a>' for href, label, extra in NAV)


def ld_json(data: dict) -> str:
    """JSON for a <script> block: "<" escaped so a title like "</script>" can't end the block."""
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


def page(title: str, desc: str, path: str, body: str, *, image: str | None = None, jsonld: dict | list | None = None,
         scripts: str = "", noindex: bool = False, og_type: str = "website", head: str = "") -> str:
    # Pages without their own image (home, about, 404) use the site card from tools/share_image.py.
    if image:
        og = f'<meta property="og:image" content="{e(image)}">'
    else:
        og = (f'<meta property="og:image" content="{BASE_URL}/share.png"><meta property="og:image:width" content="1200">'
              f'<meta property="og:image:height" content="630"><meta property="og:image:alt" content="North Pole Picks: '
              f'every Christmas movie and where to watch it.">')
    og += '<meta name="twitter:card" content="summary_large_image"><meta property="og:site_name" content="North Pole Picks">'
    lds = jsonld if isinstance(jsonld, list) else [jsonld] if jsonld else []
    ld = "".join(f'<script type="application/ld+json">{ld_json(x)}</script>' for x in lds)
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{'<meta name="robots" content="noindex">' if noindex else f'<link rel="canonical" href="{BASE_URL}{path}">'}
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{BASE_URL}{path}"><meta property="og:type" content="{og_type}">{og}
<meta name="theme-color" content="#0e1116" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="preconnect" href="https://image.tmdb.org">
<link rel="stylesheet" href="{asset("style.css")}">{head}
{ld}
</head>
<body>
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
  <a class="brand" href="/">North Pole <b>Picks</b></a>
  <nav aria-label="Main">{nav(path)}</nav>
</div></header>
{body.replace('<main', '<main id="main"', 1)}
<footer class="foot"><div class="wrap">
  <p>North Pole Picks is a free guide to Christmas movies. No cookies, no ads.
  <a href="/movies/">Every movie, A–Z</a> · <a href="/new/">New this year</a> · <a href="/about/">How we score</a></p>
  <p class="credits"><a class="tmdb" href="https://www.themoviedb.org" aria-label="The Movie Database (TMDB)"><img
  src="https://www.themoviedb.org/assets/2/v4/logos/v2/blue_short-8e7b30f73a4020692ccca9c88bafe5dcb6f8a62a4c6bc55cd9ba82bb2cd95f6c.svg"
  width="120" height="16" alt="TMDB" loading="lazy"></a>
  Movie data and images from <a href="https://www.themoviedb.org">TMDB</a>. Streaming availability from
  <a href="https://www.justwatch.com">JustWatch</a>. Critics scores via <a href="https://www.wikidata.org">Wikidata</a>.
  {imdb_credit()}  This product uses the TMDB API but is not endorsed or certified by TMDB.</p>
</div></footer>
<script>window.NPP_ANALYTICS={json.dumps(SETTINGS["analytics"])}</script>
<script src="{asset("track.js")}" defer></script>
<script src="{asset("scroll.js")}" defer></script>
{scripts}
</body>
</html>
"""


# -- pages --------------------------------------------------------------------------------------
UNSCORED_LABEL = "Not scored yet"   # same words in site/app.js and site/match.js


def next_on_tv(airings: list[dict], now: datetime) -> dict[str, str]:
    """movie id -> "📺 Freeform · Dec 12" for its next airing that hasn't ended yet (data/airings.json).
    Cards show it when the movie isn't on a main streaming service: Rudolph on CBS, a Hallmark premiere
    tonight. The site rebuilds after each airings refresh (twice a day), so the label stays current."""
    out: dict[str, tuple[str, str]] = {}
    for a in airings:
        if not a.get("movie") or not a.get("network") or not a.get("et"):
            continue
        end = a.get("end") or a.get("start")
        if end and datetime.fromisoformat(end.replace("Z", "+00:00")) <= now:
            continue
        if a["movie"] not in out or a["et"] < out[a["movie"]][0]:
            out[a["movie"]] = (a["et"], a["network"])
    today_et = now.astimezone(ET).date()
    def label(et: str, network: str) -> str:
        d = date.fromisoformat(et[:10])
        return f"📺 {network} · " + ("Today" if d == today_et else "Tomorrow" if (d - today_et).days == 1 else f"{d:%b}\u00a0{d.day}")   # "Dec 11" never splits
    return {k: label(*v) for k, v in out.items()}


def card(m: dict, track: str = "open-movie", meta: str | None = None,
         today: date | None = None, rank: int | None = None) -> str:
    """meta replaces the year line (release lists show the premiere date).
    today (release lists): mark movies playing in theaters, and tag the card with how it premiered.
    The corner tag is "New" for this season's releases (m["is_new"], set in build()), else 🎄 for a top pick.
    A movie with no Picks Score says "Not scored yet" under its title instead of a rating line."""
    sv = [SERVICE_LABELS[k] for k in services(m)]
    # Catalog cards: "Rent or buy" instead of a blank slot. Release lists skip it: their date line already
    # says where it premiered ("Dec 4 · In theaters"), and a premium rental would read as a contradiction.
    other = None if sv else other_service(m)
    # Not on a main service but airing soon: "📺 CBS · Dec 12" beats "fuboTV" or "Rent or buy".
    # Release lists skip it too: their date line already names the network ("Dec 12 · Lifetime").
    on = (f'<span class="on">{e(sv[0])}{" +" + str(len(sv) - 1) if len(sv) > 1 else ""}</span>' if sv else
          f'<span class="on soon-tv">{e(m["on_tv"])}</span>' if today is None and m.get("on_tv") else
          f'<span class="on">{e(other)}</span>' if other else
          '<span class="on buy">Rent or buy</span>' if today is None and rent_or_buy(m) else "")
    how = ""
    if today is not None:
        if seasons.in_theaters(m, today) == "now":
            on = '<span class="on th">🎟️ In theaters now</span>'
        how = f' data-how="{e((m.get("premiere") or {}).get("how") or "other")}"'
    badge = ('<span class="score new" title="New this season">New</span>' if m.get("is_new") else
             '<span class="score pick" title="Top pick: one of the best-scored Christmas movies" aria-label="Top pick">🎄</span>' if m.get("top_pick") else "")
    stars = (f'<p class="stars">{e(rating)}</p>' if (rating := card_rating(m)) else
             f'<p class="stars unscored">{UNSCORED_LABEL}</p>' if seasons.unscored(m) else "")
    return (f'<a class="card" href="/movie/{e(m["id"])}/" data-id="{e(m["id"])}" data-track="{e(track)}" data-movie="{e(m["id"])}"{how}>'
            f'<div class="art">{poster(m["poster"], m["title"], year=m.get("year"), key=m["id"])}{badge}</div>'
            f'<h3>{f"<span class=rank>{rank}.</span> " if rank else ""}{e(m["title"])}</h3><p class="meta">{e(meta_line(m) if meta is None else meta)}</p>{stars}{on}</a>')


def release_card(m: dict, today: date, track: str = "open-new") -> str:
    return card(m, track, meta=seasons.premiere_label(m, today), today=today)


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
    body = f"""<main>
<section class="hero wrap">
  <h1>Every Christmas movie, ranked.</h1>
  <p>{len(main):,} movies, one Picks Score, and where to stream each one in the US. Updated {e(updated)}.</p>
  <a class="cta" href="/match/" data-track="match-cta"><span class="cta-q">Not sure what to watch? </span><b>Take the Matchmaker quiz</b> ›</a>
</section>
<section id="browse" class="wrap finder">
  <div class="fbar">
    <input id="q" type="search" placeholder="Search {len(main):,} movies" aria-label="Search movies" autocomplete="off">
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
{new_strip(movies, today or seasons.today_us())}
<section class="wrap results" aria-label="Movies">
  <div class="countrow"><p class="count" id="count" aria-live="polite">{len(main):,} movies</p>
  {f'<a class="jump" href="#secretly" data-track="jump-secretly">🎁 Secretly Christmas ({len(secret)}) ↓</a>' if secret else ""}
</div>
  <div class="grid" id="grid" data-total="{len(main)}" data-svc-labels="{e(json.dumps(SERVICE_LABELS))}">{"".join(card(m) for m in main[:SSR_CARDS])}</div>
  {f'<noscript><p class="muted">Showing the top {SSR_CARDS}. Turn on JavaScript to browse all {len(main)}.</p></noscript>' if len(main) > SSR_CARDS else ""}
</section>
<section id="secretly" class="wrap secretly">
  <h2>🎁 Secretly Christmas</h2>
  <p class="muted">Great movies that happen at Christmas but aren't really about it. Yes, Die Hard is here. Argue amongst yourselves.</p>
  <div class="grid" id="grid-secretly">{"".join(card(m) for m in secret)}</div>
</section>
{browse_links(movies)}
</main>"""
    site_ld = {"@context": "https://schema.org", "@type": "WebSite", "name": "North Pole Picks", "url": f"{BASE_URL}/",
               "description": "Every Christmas movie, one score, and where to watch it."}
    return page("North Pole Picks: Best Christmas Movies + Where to Stream",
                f"All {len(main)} Christmas movies ranked by one score from audiences and critics, with where to stream "
                "each in the US: Netflix, Prime Video, Hulu, Disney+ and more.",
                "/", body, scripts=f'<script src="{asset("app.js")}" defer></script>', head=NOSCRIPT_CSS,
                jsonld=[site_ld, item_list(main, "Best Christmas movies")])


# TMDB lists each plan and each way to pay as its own provider: "Netflix" and "Netflix Standard with Ads",
# "Peacock Premium" and "Peacock Premium Plus", "Hallmark+ Amazon Channel" and "Hallmark+ Apple TV channel".
# On a movie page that reads like a wall of duplicates, so each service gets one button and its plans and
# channels go in small print underneath. Different services stay separate even when sold through Amazon.
CHANNELS = (("amazon channel", "Amazon"), ("apple tv channel", "Apple TV"), ("roku premium channel", "Roku"))
PLANS = ("standard with ads", "free with ads", "with ads", "premium plus", "premium", "essential", "kids")


def plan_parts(name: str) -> tuple[str, str, str | None, str | None]:
    """'Paramount+ Roku Premium Channel' -> (key 'paramount plus', label 'Paramount+', plan None, via 'Roku')."""
    label = " ".join(name.split())
    low = label.lower()
    via = plan = None
    for suffix, who in CHANNELS:
        if low.endswith(" " + suffix):
            label, low, via = label[: -len(suffix) - 1], low[: -len(suffix) - 1], who
            break
    for suffix in PLANS:
        if low.endswith(" " + suffix):
            label, low, plan = label[: -len(suffix) - 1], low[: -len(suffix) - 1], suffix.title().replace("With", "with")
            break
    key = " ".join(low.replace("+", " plus").split())
    return key, label, plan, via


def group_plans(items: list[dict]) -> list[dict]:
    """One entry per service, in TMDB's order, with 'note' listing its other plans and channels."""
    groups: dict[str, dict] = {}
    for p in items:
        key, label, plan, via = plan_parts(p["name"])
        g = groups.setdefault(key, {"name": label, "logo": None, "base": False, "extra": []})
        if "+" in label and "+" not in g["name"]:   # "Paramount Plus" and "Paramount+" are one service: show "+"
            g["name"] = label
        if not plan and not via:          # the service's own plain listing names the button
            g["name"] = label if "+" in label or "+" not in g["name"] else g["name"]
            g["base"] = True
            g["logo"] = p.get("logo") or g["logo"]
        else:
            g["logo"] = g["logo"] or p.get("logo")
            if plan != "Kids":            # a kids profile, not something you pay for
                g["extra"].append(plan or f"via {via}")
    out = []
    for g in groups.values():
        extra = list(dict.fromkeys(g["extra"]))
        vias = [x[4:] for x in extra if x.startswith("via ")]
        plans = [x for x in extra if not x.startswith("via ")]
        bits = plans + ([f"via {', '.join(vias)}"] if vias else [])
        note = (("also " if g["base"] else "") + " · ".join(bits)) if bits else ""
        out.append({"name": g["name"], "logo": g["logo"], "note": note})
    return out


def provider_row(label: str, items: list[dict], link: str | None = None, movie: str = "") -> str:
    if not items:
        return ""
    def chip(p: dict) -> str:
        note = f'<small>{e(p["note"])}</small>' if p.get("note") else ""
        inner = ((f'<img src="{IMG}/w92{e(p["logo"])}" width="36" height="36" alt="" loading="lazy">' if p.get("logo") else '')
                 + f'<span>{e(p["name"])}{note}</span>')
        if link:   # TMDB's watch page holds JustWatch's deep links into each service
            inner = (f'<a href="{e(link)}" rel="noopener" data-track="where-to-watch" data-movie="{e(movie)}" '
                     f'data-provider="{e(p["name"])}">{inner}</a>')
        return f'<li>{inner}</li>'
    chips = "".join(chip(p) for p in group_plans(items))
    return f'<div class="prow"><h3>{label}</h3><ul>{chips}</ul></div>'


GAME_VERBS = {"sip": "Take a sip", "drink": "Drink", "finish": "Finish your drink"}
GAME_NOTE = "Play responsibly: 21+ for the real thing, and hot cocoa works just as well."


def game_box(m: dict, rules: list | None) -> str:
    """The movie's drinking game card (data/drinking_games.json), or nothing."""
    if not rules:
        return ""
    items = "".join(f'<li class="{e(do)}"><b>{GAME_VERBS.get(do, e(do).title())}</b> when {e(when)}</li>' for do, when in rules)
    return (f'<section class="wrap game" id="drinking-game"><h2>🍻 Drinking game</h2>'
            f'<ul>{items}</ul><p class="muted small">{GAME_NOTE} <a href="/drinking-games/">More drinking games</a></p></section>')


def similar_box(picks: list[dict]) -> str:
    if not picks:
        return ""
    return (f'<section class="wrap alike"><h2>More like this</h2>'
            f'<div class="grid row">{"".join(card(o, "similar") for o in picks)}</div></section>')


def theater_row(m: dict, today: date) -> str:
    """'In theaters now' (with a showtimes search) or 'In theaters Dec 25' at the top of Where to watch."""
    state = seasons.in_theaters(m, today)
    if state is None:
        return ""
    if state == "soon":
        d = seasons.premiere_date(m)
        return f'<p class="theaters">🎟️ <b>In theaters {d:%b} {d.day}</b></p>'
    q = quote_plus(f"{m['title']} showtimes")
    return (f'<p class="theaters">🎟️ <b>In theaters now</b> · <a href="https://www.google.com/search?q={q}" rel="noopener" '
            f'data-track="showtimes" data-movie="{e(m["id"])}">Find showtimes</a></p>')


def change_notes(events: list[dict]) -> str:
    """'Arrived on Hulu Dec 2' / 'Left Netflix Dec 3': streaming changes we saw in our own daily data."""
    if not events:
        return ""
    def item(x: dict) -> str:
        svc = e(SERVICE_LABELS.get(x["service"], x["service"]))
        if x["change"] == "leaving":   # advance date from the Streaming Availability API (npp/leaving.py)
            checked = f' <span class="muted">· checked {short_date(x["checked"])}</span>' if x.get("checked") else ""
            return f'<li class="leaving">⏳ Scheduled to leave {svc} {short_date(x["date"])}{checked}</li>'
        return (f'<li class="{e(x["change"])}">{"🆕 Arrived on" if x["change"] == "added" else "👋 Left"} '
                f'{svc} <span class="muted">{short_date(x["date"])}</span></li>')
    return f'<ul class="moves">{"".join(item(x) for x in events)}</ul>'


def short_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%b} {d.day}"


def watch_cta(m: dict, today: date) -> str:
    """The movie page's main button: the first subscription service, else free / theaters / rent."""
    p = m.get("providers", {})
    sv = services(m)
    if sv and sv[0] != "free":
        return f"📺 Stream on {SERVICE_LABELS[sv[0]]}"
    if sv:
        return "📺 Watch free"
    if (other := other_service(m)):
        return f"📺 Stream on {other}"
    if seasons.in_theaters(m, today) == "now":
        return "🎟️ In theaters now"
    if p.get("rent") or p.get("buy"):
        return "📺 Rent or buy"
    return "📺 Where to watch"


def thin(m: dict, today: date | None = None) -> bool:
    """Nothing to show yet: no score, nowhere to watch, not in theaters. These pages stay up for visitors
    but are kept out of Google (noindex, not in the sitemap) until they have something to offer."""
    p = m.get("providers") or {}
    return ((m.get("score") or {}).get("picks") is None
            and not any(p.get(k) for k in ("flatrate", "free", "ads", "rent", "buy"))
            and not theater_row(m, today or seasons.today_us()))


def rank_box(m: dict, ranks: list[tuple[str, str, int, int]] | None) -> str:
    """Where this movie stands on each best-of list page it appears on, with links (our own data, our own words)."""
    if not ranks:
        return ""
    items = "".join(f'<li><b>#{n:,}</b> of {t:,} · ' + (f'<a href="{e(path)}">{e(label)}</a>' if path else e(label)) + '</li>'
                    for path, label, n, t in ranks)
    return f'<section class="wrap ranks"><h2>Where {e(m["title"])} ranks</h2><ul class="rk">{items}</ul></section>'


def _host(url: str) -> str:
    h = url.split("//", 1)[-1].split("/", 1)[0].removeprefix("www.")
    return {"en.wikipedia.org": "Wikipedia", "wikidata.org": "Wikidata"}.get(h, h)


def _src(url: str | None, srcs: list[str]) -> str:
    """A small numbered link to the page a fact came from; the full list sits under the section."""
    if not url:
        return ""
    if url not in srcs:
        srcs.append(url)
    n = srcs.index(url) + 1
    return f' <a class="sref" href="{e(url)}" rel="noopener nofollow" title="Source: {e(_host(url))}">[{n}]</a>'


def _money(n: int | None) -> str:
    if not n:
        return ""
    return f"${n / 1e9:.2f} billion" if n >= 1e9 else f"${n / 1e6:.0f} million" if n >= 1e7 else f"${n / 1e6:.1f} million"


def _clock(t: str | None) -> str:
    if not t:
        return ""
    h, mi = (int(x) for x in t.split(":"))
    return f"{(h % 12) or 12}{':%02d' % mi if mi else ''} {'AM' if h < 12 else 'PM'} ET"


CONN = {"sequel": "Sequel", "prequel": "Prequel", "remake": "Remake", "remake_of": "Remake of", "based_on": "Based on",
        "adapted_as": "Adapted as", "spinoff": "Spin-off", "same_universe": "Same world as", "shared_cast": "Same stars as",
        "series": "Same series", "inspired_by": "Inspired by", "followed_by": "Sequel", "follows": "Prequel"}


def research_box(m: dict, x: dict | None, places: dict[str, str], tv_checked: str = "") -> str:
    """'Behind the scenes': where it's set and filmed, Christmas level, fun facts, connections, box office,
    awards, December TV airings and search interest. Each fact links to where we found it (our own words)."""
    if not x:
        return ""
    srcs: list[str] = []
    rows = []

    def place_list(items: list[dict], link: bool = True) -> str:
        out = []
        for p in items:
            hub = next((s for s, _ in research.hubs_for(p) if s in places), None) if link else None
            name = e(research.place_text(p)) + (" <span class=\"muted\">(fictional)</span>" if p.get("fictional") else "")
            out.append((f'<a href="/set-in/{hub}/">{name}</a>' if hub else name) + _src(p.get("source"), srcs))
        return "; ".join(out)

    if x.get("set_in"):
        rows.append(f"<li><span>Set in</span><b>{place_list(x['set_in'])}</b></li>")
    if x.get("filmed_in"):
        rows.append(f"<li><span>Filmed in</span><b>{place_list(x['filmed_in'], link=False)}</b></li>")
    lv = x.get("level") or {}
    if lv.get("value"):
        v = int(lv["value"])
        rows.append(f'<li><span>Christmas level</span><b><span class="lvl" aria-hidden="true">{"🎄" * v}{"<i>🎄</i>" * (5 - v)}</span> '
                    f'{v}/5 · {research.LEVEL_LABELS.get(v, "")}<small>{e(lv.get("why"))}</small></b></li>')
    bo = x.get("box_office") or {}
    money = []
    if bo.get("worldwide_usd"):
        money.append(f"{_money(bo['worldwide_usd'])} worldwide")
    elif bo.get("gross_usd"):
        money.append(f"{_money(bo['gross_usd'])} at the box office")
    if bo.get("budget_usd"):
        money.append(f"with a budget of {_money(bo['budget_usd'])}")
    if money:
        rows.append(f"<li><span>Box office</span><b>{e(' '.join(money)).capitalize()}{_src(bo.get('source'), srcs)}</b></li>")
    it = x.get("interest") or {}
    if it.get("dec_2025"):
        rows.append(f'<li><span>Search interest</span><b>{it["dec_2025"]:,} Wikipedia views last December'
                    + _src(f"https://en.wikipedia.org/wiki/{it['article'].replace(' ', '_')}" if it.get("article") else None, srcs)
                    + f'<small>#{it["rank"]:,} of {it["of"]:,} Christmas movies we track</small></b></li>')
    blocks = [f'<ul class="facts-kv">{"".join(rows)}</ul>'] if rows else []
    if x.get("facts"):
        blocks.append("<h3>Fun facts</h3><ul class=\"fun\">" + "".join(
            f"<li>{e(f['text'])}{_src(f.get('source'), srcs)}</li>" for f in x["facts"][:5]) + "</ul>")
    if x.get("connections"):
        items = []
        for c in x["connections"]:
            t = e(c["title"]) + (f" ({c['year']})" if c.get("year") else "")
            t = f'<a href="/movie/{e(c["movie"])}/">{t}</a>' if c.get("movie") else t
            items.append(f"<li><span>{e(CONN.get(c.get('type'), 'Related'))}</span> {t}{_src(c.get('source'), srcs)}</li>")
        blocks.append(f'<h3>Connected movies</h3><ul class="conn">{"".join(items)}</ul>')
    if x.get("awards"):
        blocks.append("<h3>Awards</h3><ul class=\"fun\">" + "".join(
            f"<li>{e(a['text'])}{' (' + str(a['year']) + ')' if a.get('year') and str(a['year']) not in a['text'] else ''}"
            f"{_src(a.get('source'), srcs)}</li>" for a in x["awards"][:4]) + "</ul>")
    if x.get("tv"):
        items = "".join(
            f'<li><b>{date.fromisoformat(a["date"]):%a %b} {date.fromisoformat(a["date"]).day}</b> · {e(_clock(a.get("time_et")))} · '
            f'{e(a["channel"])}{" · <span class=badge>Premiere</span>" if a.get("premiere") else ""}{_src(a.get("source"), srcs)}</li>'
            for a in x["tv"])
        when = f" as listed {e(tv_checked)}" if tv_checked else ""
        blocks.append(f'<h3>On TV this December</h3><ul class="tv">{items}</ul>'
                      f'<p class="muted small">US cable schedules{when}. Channels shuffle times, so check your guide.'
                      + (' <a href="/hallmark/">Hallmark tonight and this week →</a>'
                         if any("hallmark" in (a.get("channel") or "").lower() for a in x["tv"]) else "") + '</p>')
    if not blocks:
        return ""
    refs = "".join(f'<li><a href="{e(u)}" rel="noopener nofollow">{e(_host(u))}</a></li>' for u in srcs)
    return (f'<section class="wrap bts" id="behind-the-scenes"><h2>Behind the scenes</h2>{"".join(blocks)}'
            f'<details class="srcl"><summary>Sources ({len(srcs)})</summary><ol>{refs}</ol>'
            '<p class="muted small">Facts are written in our own words from the pages listed. Spot something wrong? '
            '<a href="/about/">Tell us</a>.</p></details></section>')


def place_page(slug: str, label: str, ms: list[dict], season: int, others: list[tuple[str, str, int]]) -> str:
    """'Christmas movies set in Chicago': every movie whose story takes place there, best first."""
    where = label
    h1 = f"Christmas movies set in {where}"
    title = f"Christmas Movies Set in {where} ({season})"
    lede = (f"{len(ms)} Christmas movies whose story takes place in {e(where)}, ranked by Picks Score, "
            "with where to stream each one in the US.")
    top = ", ".join(m["title"] for m in ms[:3])
    desc = clip(f"{len(ms)} Christmas movies set in {where}, best first. Top picks: {top}.")
    grid = "".join(card(m, "open-place", rank=i) for i, m in enumerate(ms[:LIST_MAX], 1))
    more = "".join(f'<a class="pill" href="/set-in/{s}/">{e(lab)} <span class="muted">{n}</span></a>'
                   for s, lab, n in others if s != slug)
    body = f"""<main>
<section class="hero wrap">
  <h1>{e(h1)}</h1>
  <p>{lede}</p>
</section>
<section class="wrap"><div class="grid">{grid}</div></section>
<section class="wrap lists"><h2>More places</h2><nav class="pills wrapline" aria-label="Movies by place">{more}</nav>
<p class="muted small"><a href="/set-in/">Every place →</a></p></section>
</main>"""
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": "Where they're set", "item": f"{BASE_URL}/set-in/"},
        {"@type": "ListItem", "position": 3, "name": h1, "item": f"{BASE_URL}/set-in/{slug}/"}]}
    full = f"{title} · North Pole Picks"
    return page(full if len(full) <= TITLE_MAX else title, desc, f"/set-in/{slug}/", body,
                jsonld=[item_list(ms, h1), crumbs])


def places_index_page(places: list[tuple[str, str, int]]) -> str:
    items = "".join(f'<li><a href="/set-in/{s}/">{e(lab.removeprefix("the "))}</a> <span class="muted">{n} movies</span></li>'
                    for s, lab, n in places)
    body = f"""<main>
<section class="hero wrap">
  <h1>Christmas movies by where they're set</h1>
  <p>Find Christmas movies that take place in your city, state or country. Places with at least {research.PLACE_MIN} movies get a page.</p>
</section>
<section class="wrap"><ul class="azlist">{items}</ul></section>
</main>"""
    return page("Christmas Movies by Where They're Set · North Pole Picks",
                clip(f"Christmas movies set in {', '.join(lab for _, lab, _ in places[:5])} and more, ranked."),
                "/set-in/", body)


def critics_outlets(ratings: dict) -> int:
    """How many critics outlets (Rotten Tomatoes, Metacritic) have scored a movie."""
    return sum(1 for k in ("rt", "metacritic") if (ratings.get(k) or {}).get("value") is not None)


def home_premiere_sentence(m: dict) -> str:
    """'First aired Dec 27, 2000 on ORF eins and Das Erste (Austria and Germany).' for foreign TV movies."""
    h = m.get("home_premiere") or {}
    if not h.get("where"):
        return ""
    when = ""
    if h.get("date"):
        d = date.fromisoformat(h["date"])
        when = f" {d:%b} {d.day}, {d.year}"
    verb = "First streamed" if h.get("how") == "streaming" else "First aired"
    return f"{verb}{when} on {h['where']}" + (f" ({h['country']})" if h.get("country") else "") + "."


def movie_page(m: dict, updated: str = "", alike: list[dict] | None = None, game: list | None = None,
               today: date | None = None, moves: list[dict] | None = None,
               ranks: list[tuple[str, str, int, int]] | None = None, extra: dict | None = None,
               places: dict[str, str] | None = None, tv_checked: str = "") -> str:
    s, r, p = m.get("score") or {}, m.get("ratings", {}), m.get("providers", {})
    # Only TMDB's rating is shown as a raw number: its API terms cover display with attribution.
    # IMDb, Rotten Tomatoes and Metacritic feed the Picks Score but are never republished as-is
    # until there's written permission to display them (see PUBLIC_RATINGS).
    srcs = "".join(f'<li><span>{label}</span><b>{"★ " if k in VOTE_SOURCES else ""}{rating_text(k, v)}'
                   + (f'<small> · {v["votes"]:,} votes</small>' if k in VOTE_SOURCES else "") + "</b></li>"
                   for k, label, v in public_ratings(m))
    hidden = [label for k, label in RATING_LABELS.items() if k not in PUBLIC_RATINGS and k != "tmdb"
              and (k != "imdb" or imdb_on())]
    also = ", ".join(hidden[:-1]) + " and " + hidden[-1] if len(hidden) > 1 else "".join(hidden)
    note = (f'<p class="muted small">The Picks Score also draws on {also}. ' if also else '<p class="muted small">') + \
        '<a href="/about/">How we score</a></p>'
    # The Critics sub-score is shown only when it blends two outlets: with Rotten Tomatoes alone it would
    # just be the Tomatometer under another name. It still counts toward the Picks Score either way.
    shown = {"audience", "crowd"} | ({"critics"} if critics_outlets(r) >= 2 else set())
    sub = "".join(f'<li><span>{n}</span><b>{s[k]}</b></li>'
                  for n, k in (("Audience", "audience"), ("Critics", "critics"), ("Crowd", "crowd"))
                  if k in shown and s.get(k) is not None)
    lists_li = ""
    if s.get("buzz"):
        b = s["buzz"]
        lists_li = (f'<li title="Named on {b["lists"]} of the {b["of"]} best-of lists we track">'
                    f'<span>Best-of lists</span><b>{b["lists"]} of {b["of"]}</b></li>')
    pick_tag = '<span class="badge pick">🎄 Top pick</span>' if m.get("top_pick") else ""
    noscore = (f'<p class="muted noscore"><span class="badge">{UNSCORED_LABEL}</span> '
               + ("It's new this season, so there aren't enough ratings yet. We'll score it once people start watching.</p>"
                  if seasons.is_new(m, today or seasons.today_us()) else
                  "Not enough ratings from our sources yet to give it a Picks Score.</p>"))
    # Up top: the ratings people know (only sources whose terms allow display) and best-of lists.
    # The Picks Score sits lower down, with how it was worked out: the site is for finding a movie.
    ratebox = (f'<div class="ratebox"><ul class="sub">{srcs}{lists_li}</ul>{pick_tag}</div>'
               if srcs or lists_li or pick_tag else noscore if s.get("picks") is None else "")
    scorebox = (f'<div class="scorebox"><h2>Picks Score <b class="pnum">{s["picks"]}</b></h2>'
                f'<ul class="sub">{sub}</ul>'
                f'<p class="muted conf">{e((s.get("confidence") or "low").title())} confidence · <a href="/about/">how it works</a></p></div>'
                if s.get("picks") is not None else noscore)
    only = ('<p class="muted aonly"><span class="badge">Audience-only</span> No critics score yet, so this one is '
            'based on audience ratings alone.</p>' if s.get("audience_only") else "")
    row = lambda label, items: provider_row(label, items, p.get("link"), m["id"])
    watch = (row("Stream with a subscription", p.get("flatrate", [])) + row("Free", p.get("free", []) + p.get("ads", []))
             + row("Rent", p.get("rent", [])) + row("Buy", p.get("buy", [])))
    theaters = theater_row(m, today or seasons.today_us())
    watch = watch or ("" if theaters else '<p class="muted">No US watch options listed yet. Check your streaming service for availability.</p>')
    watch = theaters + change_notes(moves or []) + watch
    if updated:
        watch += (f'<p class="muted small">US streaming availability as of {e(updated)}. Catalogs change often in December, '
                  'so check the service before you settle in.</p>')
    if any(x["change"] == "leaving" for x in moves or []):
        watch += f'<p class="muted small">{LEAVING_CREDIT}</p>'
    if p.get("link"):
        watch += (f'<p class="muted"><a href="{e(p["link"])}" rel="noopener" data-track="where-to-watch" '
                  f'data-movie="{e(m["id"])}">Check watch options via TMDB / JustWatch</a></p>')
    trailer = (f'<a class="btn ghost" href="https://www.youtube.com/watch?v={e(m["trailer"])}" rel="noopener" '
               f'data-track="trailer" data-movie="{e(m["id"])}">▶ Watch trailer</a>'
               if m.get("trailer") else "")
    backdrop = f' style="--bd:url({IMG}/w1280{e(m["backdrop"])})"' if m.get("backdrop") else ""
    tags = "".join(f'<a class="tag" href="{vibe_path(v)}">{VIBE_LABELS[v]}</a>' if v in LIST_VIBES else
                   f'<a class="tag" href="/?vibe={v}#browse">{VIBE_LABELS[v]}</a>' for v in VIBE_LABELS if v in m["vibes"])
    if m.get("secretly"):
        tags = '<a class="tag" href="/#secretly">🎁 Secretly Christmas</a>' + tags
    sv = group_plans(streams(m))   # "Netflix", not "Netflix, Netflix Standard with Ads"
    where = f"Stream it on {', '.join(x['name'] for x in sv[:3])}." if sv else ""
    rated = (f"{card_rating(m)}." if card_rating(m) else "") + (" A North Pole Picks top pick." if m.get("top_pick") else "")
    desc = clip(f"{with_year(m)}: " + " ".join(x for x in (rated, where, m["overview"]) if x))
    body = f"""<main class="movie">
<div class="backdrop"{backdrop}></div>
<article class="wrap mv">
  <div class="mv-art">{poster(m["poster"], m["title"], "hero", m.get("year"), m["id"])}</div>
  <div class="mv-head">
    <h1>{e(m["title"])}</h1>
    <p class="meta">{e(meta_line(m))}{" · " + e(", ".join(m["genres"][:3])) if m["genres"] else ""}</p>
    {f'<p class="tagline">{e(m["tagline"])}</p>' if m.get("tagline") else ""}
    {f'<p class="premiere"><a href="/new/">🆕</a> {e(prem)}</p>' if not m.get("home_premiere") and (prem := seasons.premiere_sentence(m, today or seasons.today_us())) else ""}
  </div>
  <div class="mv-score">{ratebox}</div>
  <div class="mv-body">
    <div class="acts"><a class="btn" href="#watch" data-track="watch-jump" data-movie="{e(m["id"])}">{e(watch_cta(m, today or seasons.today_us()))}</a>{trailer}{'<a class="btn ghost" href="#drinking-game">🍻 Drinking game</a>' if game else ""}</div>
    <p class="overview">{e(m["overview"])}</p>
    {f'<p class="muted">{e(" · ".join(x for x in (("Directed by " + m["director"]) if m.get("director") else "", tags_mod.RELEASE_LABELS.get(m.get("release") or "", "")) if x))}</p>' if m.get("director") or m.get("release") else ""}
    {f'<p class="muted">{e(home)}</p>' if (home := home_premiere_sentence(m)) else ""}
    {f'<p class="muted">{e(advisory_line(m))}</p>' if m.get("advisories") else ""}
    <div class="tags">{tags}</div>
  </div>
</article>
<section class="wrap two">
  <div id="watch"><h2>Where to watch {e(m["title"])}</h2>{watch}</div>
  <div class="picks-col">{scorebox}{only}{note}</div>
</section>
{research_box(m, extra, places or {}, tv_checked)}
{rank_box(m, ranks)}
{game_box(m, game)}
{similar_box(alike or [])}
</main>"""
    mins = m.get("runtime")
    ld = {"@context": "https://schema.org", "@type": "Movie", "name": m["title"], "datePublished": m.get("release_date"),
          "description": m["overview"] or None, "image": f"{IMG}/w500{m['poster']}" if m.get("poster") else None,
          "url": f"{BASE_URL}/movie/{m['id']}/", "genre": m.get("genres") or None,
          "duration": f"PT{mins // 60}H{mins % 60}M" if mins else None, "contentRating": m.get("certification"),
          "inLanguage": m.get("lang"),
          "director": {"@type": "Person", "name": m["director"]} if m.get("director") else None,
          "sameAs": f"https://www.imdb.com/title/{m['imdb_id']}/" if m.get("imdb_id") else None}
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": m["title"], "item": f"{BASE_URL}/movie/{m['id']}/"}]}
    # No aggregateRating: the Picks Score isn't ratings collected on this site, and the vote count
    # would have republished IMDb's numbers in structured data.
    return page(movie_title(m), desc, f"/movie/{m['id']}/", body, noindex=thin(m, today),
                image=f"{IMG}/w780{m['backdrop']}" if m.get("backdrop") else None, og_type="video.movie",
                jsonld=[{k: v for k, v in ld.items() if v is not None}, crumbs])


def movie_title(m: dict) -> str:
    """'Elf (2003): Where to Watch & Stream · North Pole Picks', shortened so Google shows the start in full:
    the brand goes first, then '& Stream', so the movie and 'Where to Watch' always survive."""
    core = f"{with_year(m)}: Where to Watch"
    for t in (f"{core} & Stream · North Pole Picks", f"{core} · North Pole Picks", f"{core} & Stream"):
        if len(t) <= TITLE_MAX:
            return t
    return core


TITLE_MAX = 60   # Google cuts search titles at about 60 characters


def about_page() -> str:
    listed = lists.load()
    scoring = lists.scoring_lists(listed)
    sources = "".join(f'<li><a href="{e(L["url"])}" rel="nofollow noopener" target="_blank">{e(L["publisher"])}</a>: '
                      f'{e(L["title"])}</li>' for L in sorted(scoring, key=lambda L: L["publisher"].lower()))
    body = """<main class="wrap prose">
<h1>How the Picks Score works</h1>
<p>Every movie gets one number out of 100 that answers one question: <b>how good is this to watch at Christmas?</b>
Not "is it great cinema", but "will you be glad you put it on". It's built from three parts, plus a bonus.</p>
<h2>1. Audience (40%)</h2>
<p>{audience_sources}, mapped onto 0–100. A TV movie with 40 votes averaging 8.9 shouldn't outrank <em>Home Alone</em>,
so ratings are pulled toward the average Christmas movie until they have enough votes to stand on their own. It's the
same idea IMDb uses for its Top 250:</p>
<pre>adjusted = v/(v+m) × rating + m/(v+m) × average</pre>
<p>where <code>v</code> is the movie's vote count and <code>m</code> is {priors}.</p>
<h2>2. Crowd (40%)</h2>
<p>How many people have actually rated it, on a log scale: 1,000 ratings scores 0 and a million or more scores 100.
It counts ratings, not views, but it's a good sign of how widely a movie is known and loved. Christmas movies get
rewatched every year, and a movie millions of people have rated is a safer pick for tonight than one critics loved
and almost nobody has seen. That's why <em>Elf</em> and <em>Christmas Vacation</em> rank where people expect.</p>
<h2>3. Critics (20%)</h2>
<p>Rotten Tomatoes (55%) and Metacritic (45%), from Wikidata. Critics still count, and when both have scored a
movie its page shows the Critics score on its own, so you can see where they disagree with everyone else. If a movie
has no critics score yet, it's marked <b>Audience-only</b>.</p>
<h2>4. Best-of lists (bonus, up to +10)</h2>
<p>Critics and editors publish "best Christmas movies" lists every year. We track {nlists} of them, and a movie
gets a bonus for every list that names it: on all of them is +10, on a quarter of them is +5, on one is +2. The first
few mentions count the most. It only ever adds points, so a movie nobody has ranked yet keeps the score its ratings
earned. We record only which movies each list names, never the lists' order or writing.</p>
<details class="sources"><summary>The lists we track</summary><ul>{sources}</ul>
<p class="muted small">Last checked {checked}.</p></details>
<h2>How we checked it</h2>
<p>The weights were tuned against a benchmark: crowd favorites like <em>Elf</em>, <em>Home Alone</em> and
<em>The Muppet Christmas Carol</em> should rank near the top, classics like <em>It's a Wonderful Life</em> and
<em>A Charlie Brown Christmas</em> should stay there, and duds like <em>Home Alone 4</em> should sink. That benchmark runs
as a test every time the data refreshes, so the ranking can't quietly drift.</p>
<h2>Where to watch</h2>
<p>Where each movie streams, rents and sells in the US comes from <a href="https://www.justwatch.com">JustWatch</a>, via
TMDB, and we check it every day in December. "Just added" and "just left" notes are changes we saw in our own daily check.
"Scheduled to leave" dates come from the <a href="{leaving_url}" rel="noopener">{leaving_name}</a>, and we only show one
while our own data still lists the movie on that service.</p>
<h2>Confidence</h2>
<p><b>High</b> means three or more rating sources and 5,000+ votes. <b>Medium</b> means two sources and 300+ votes.
Everything else is <b>low</b>, so treat it as a rough guide.</p>
<p class="muted">Built by Brent Unkrich. Movie data and ratings are refreshed regularly throughout December.</p>
</main>"""
    body = (body.replace("{audience_sources}", "IMDb ratings (from IMDb's own dataset) and TMDB ratings" if imdb_on()
                         else "TMDB ratings")
            .replace("{priors}", "2,500 for IMDb and 150 for TMDB" if imdb_on() else "150")
            .replace("{nlists}", str(len(scoring))).replace("{sources}", sources)
            .replace("{checked}", e(listed.get("checked", "")))
            .replace("{leaving_url}", leaving.CREDIT_URL).replace("{leaving_name}", leaving.CREDIT_NAME))
    return page("How the Picks Score Works · North Pole Picks",
                "How North Pole Picks combines audience ratings, critics, rating popularity and best-of lists into one score.",
                "/about/", body)


def games_page(movies: list[dict]) -> str:
    grid = "".join(card(m, "open-game") for m in movies)
    body = f"""<main class="wrap">
<section class="hero"><h1>🍻 Christmas movie drinking games</h1>
<p>A simple set of rules for {len(movies)} Christmas favorites. Pick a movie, pour something festive, and play along.
{GAME_NOTE}</p></section>
<div class="grid">{grid}</div>
</main>"""
    return page("Christmas Movie Drinking Games · North Pole Picks",
                f"Drinking game rules for {len(movies)} Christmas movies, from Elf and Home Alone to Die Hard.",
                "/drinking-games/", body)


def season_nav(current: int, archive: list[int], here: int) -> str:
    years = [current, *archive]
    if len(years) < 2:
        return ""
    links = "".join(f'<a class="pill" aria-current="{"page" if y == here else "false"}" '
                    f'href="{"/new/" if y == current else f"/new/{y}/"}">{y}</a>' for y in years)
    return f'<nav class="pills seasons" aria-label="Seasons">{links}</nav>'


def item_list(movies: list[dict], name: str) -> dict:
    """schema.org ItemList, so search engines read a release list as a list of movies."""
    return {"@context": "https://schema.org", "@type": "ItemList", "name": name, "itemListElement": [
        {"@type": "ListItem", "position": i, "url": f"{BASE_URL}/movie/{m['id']}/"} for i, m in enumerate(movies[:100], 1)]}


HOW_FILTERS = [("all", "All"), ("theaters", "🎟️ Theaters"), ("tv", "📺 TV"), ("streaming", "🍿 Streaming")]


def how_filter(movies: list[dict]) -> str:
    """No-JavaScript filter chips for release lists: radio buttons + CSS (:has) hide the other cards."""
    present = {(m.get("premiere") or {}).get("how") for m in movies}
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
    return (f'<section class="wrap"><h2>📺 Just added &amp; just left streaming</h2><p class="muted small">What changed on '
            f'Netflix, Prime Video, Disney+, Hulu, Max, Peacock, Paramount+, AMC+ and Apple TV in the last '
            f'{changes.SHOW_DAYS} days, from our daily US check (data from JustWatch). We only see a change once it happens, '
            f'so this isn\'t a "leaving soon" list.</p><ul class="moves list">{items}</ul></section>')


LEAVING_CREDIT = (f'Leaving dates from the <a href="{leaving.CREDIT_URL}" rel="noopener">{leaving.CREDIT_NAME}</a>.')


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
    return (f'<section class="wrap" id="leaving"><h2>⏳ Leaving streaming soon</h2><p class="muted small">Christmas movies '
            f'scheduled to leave a major US streaming service in the next few weeks, soonest first. Services sometimes '
            f'change plans, so check before you count on it.{checked} {LEAVING_CREDIT}</p>'
            f'<ul class="moves list">{items_html}</ul></section>')


def new_page(movies: list[dict], today: date, archive: list[int], moves: list[dict] | None = None,
             gone: list[dict] | None = None) -> str:
    """/new/: this season. Upcoming (soonest first) on top, then everything out so far (newest first)."""
    season = seasons.current_season(today)
    upcoming, out = seasons.split_season(movies, season, today)
    grid = lambda ms: f'<div class="grid">{"".join(release_card(m, today) for m in ms)}</div>'
    soon = (f'<section class="wrap"><h2>📅 Coming up</h2><p class="muted small">Premiere dates are US dates. '
            f'TV movies usually air at 8 PM on the network and stream later.</p>{grid(upcoming)}</section>' if upcoming else "")
    now = (f'<section class="wrap"><h2>🍿 Out now</h2><p class="muted small">Newest first. Movies that say <b>{UNSCORED_LABEL}</b> '
           f'don\'t have enough ratings for a Picks Score yet.</p>{grid(out)}</section>' if out else "")
    empty = "" if upcoming or out else f'<section class="wrap"><p class="muted">No {season} Christmas movies announced yet. Check back soon.</p></section>'
    total = len(upcoming) + len(out)
    body = f"""<main>
<section class="hero wrap">
  <h1>🆕 New Christmas movies {season}</h1>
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
<section class="hero wrap">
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


def load_games(path: Path = ROOT / "data" / "drinking_games.json") -> dict[str, list]:
    try:
        return json.loads(path.read_text()).get("games", {})
    except FileNotFoundError:   # a typo in the JSON must fail the build, not quietly empty the page
        return {}


# -- list pages: one crawlable, ranked page per vibe and per streaming service -----------------
# These answer the searches people make in December ("best Hallmark Christmas movies",
# "Christmas movies on Netflix"). Netflix originals come from the premiere network (catalog.derived_vibes).
LIST_VIBES = list(VIBE_LABELS)
VIBE_TITLES = {"classic": "Classic Christmas Movies (Before 1975)", "netflix-original": "Netflix Original Christmas Movies",
               "concert": "Christmas Concerts and Specials", "comedy": "Christmas Comedies", "romance": "Christmas Romance Movies",
               "family": "Family Christmas Movies", "animated": "Animated Christmas Movies",
               "hallmark": "Hallmark Christmas Movies", "lifetime": "Lifetime Christmas Movies",
               "musical": "Christmas Musicals", "drama": "Christmas Drama Movies", "action": "Christmas Action Movies",
               "horror": "Christmas Horror Movies", "magic": "Christmas Fantasy Movies",
               "thriller": "Christmas Thrillers", "mystery": "Christmas Mystery Movies",
               "documentary": "Christmas Documentaries", "gaf": "Great American Family Christmas Movies",
               "theatrical": "Christmas Movies Released in Theaters",
               "cozy": "Cozy Christmas Movies", "tearjerker": "Sad Christmas Movies That Make You Cry",
               "spooky": "Spooky Christmas Movies", "kids": "Christmas Movies for Kids",
               "date-night": "Christmas Movies for Date Night", "grown-ups": "Christmas Movies for Grown-Ups",
               "short": "Short Christmas Movies and Specials", "santa": "Santa Claus Movies",
               "carol": "Versions of A Christmas Carol", "small-town": "Small-Town Christmas Movies",
               "royal": "Royal Christmas Romance Movies", "fake-dating": "Fake-Dating Christmas Romances",
               "swap": "Christmas Swap and Switch Movies", "time-loop": "Christmas Time-Loop and Time-Travel Movies",
               "snowed-in": "Snowed-In Christmas Movies", "faith": "Faith-Based Christmas Movies",
               "lgbtq": "LGBTQ+ Christmas Movies",
               "adventure": "Christmas Adventure Movies", "scifi": "Sci-Fi Christmas Movies",
               "crime": "Christmas Crime and Heist Movies", "history": "Christmas War and History Movies",
               "western": "Christmas Westerns and Ranch Movies", "stop-motion": "Stop-Motion Christmas Movies and Specials",
               "international": "Non-English Christmas Movies", "wedding": "Christmas Wedding Movies",
               "dogs": "Christmas Movies with Dogs and Pets", "true-story": "Christmas Movies Based on True Stories",
               "sequel": "Christmas Movie Sequels", "hanukkah": "Hanukkah and Interfaith Holiday Movies",
               "black-leads": "Christmas Movies with Black Leads", "latino-leads": "Christmas Movies with Latino Leads"}
# Words a list page's "Best ..." heading keeps capitalised (names, not ordinary words)
KEEP_CASE = ("Great American Family", "Black", "Latino", "Hanukkah", "Sci-Fi", "A Christmas Carol", "Christmas", "Hallmark", "Lifetime", "Netflix", "Santa", "Claus",
             "LGBTQ+", "Non-English")
DECADES = range(1900, 2030, 10)   # /best/1990s/ etc.; a decade with fewer than LIST_MIN movies is skipped
LIST_MIN = 6     # skip a list page with fewer movies than this
LIST_MAX = 100   # cards per list page; keeps every page light (the home page browses the rest)


def clip(text: str, n: int = 158) -> str:
    """Trim to n characters at a word boundary, so search snippets never end mid-word."""
    text = " ".join(text.split())
    if len(text) <= n:
        return text
    cut = text[:n - 1].rsplit(" ", 1)[0].rstrip(",;:-–")
    return cut + "…"


def vibe_path(v: str) -> str:
    return f"/best/{v}/"


def decade_path(d: int) -> str:
    return f"/best/{d}s/"


def service_path(k: str) -> str:
    return f"/streaming/{k}/"


def list_targets(movies: list[dict]) -> list[tuple[str, str, list[dict]]]:
    """(path, heading, movies best first) for every list page with enough movies."""
    main = [m for m in movies if not m.get("secretly")]
    out = [(vibe_path(v), VIBE_TITLES[v], [m for m in main if v in m["vibes"]]) for v in LIST_VIBES]
    out += [(service_path(k), f"Christmas Movies on {label}", [m for m in main if k in services(m)])
            for k, label in SERVICE_LABELS.items()]
    out += [(decade_path(d), f"{d}s Christmas Movies", [m for m in main if d <= (m.get("year") or 0) < d + 10])
            for d in DECADES]
    return [t for t in out if len(t[2]) >= LIST_MIN]


def browse_links(movies: list[dict]) -> str:
    """Plain links to every list page, so search engines (and people without JS) can reach them."""
    targets = list_targets(movies)
    vibes = [(p, h) for p, h, _ in targets if p.startswith("/best/") and p.split("/")[2] in VIBE_LABELS]
    decades = [(p, p.split("/")[2]) for p, _, _ in targets if p.startswith("/best/") and p.split("/")[2] not in VIBE_LABELS]
    svcs = [(p, SERVICE_LABELS[p.split("/")[2]]) for p, _, _ in targets if p.startswith("/streaming/")]
    link = lambda p, t: f'<a class="pill" href="{p}">{e(t)}</a>'
    have = {p.split("/")[2] for p, _ in vibes}
    vibe_navs = "".join(
        f'<p class="muted small">{cap}</p><nav class="pills wrapline" aria-label="{cap}">'
        + "".join(link(vibe_path(v), VIBE_LABELS[v]) for v in tags if v in have) + "</nav>"
        for cap, (_, tags) in zip(("Best by kind", "Best by mood and audience", "Best by story"), VIBE_ROWS)
        if have & set(tags))
    return ('<section class="wrap lists"><h2>Christmas movie lists</h2>'
            f'<p class="muted small">Streaming on</p><nav class="pills wrapline" aria-label="By streaming service">'
            f'{"".join(link(p, t) for p, t in svcs)}</nav>'
            '<p class="muted small">On TV</p><nav class="pills wrapline" aria-label="On TV">'
            f'{link("/on-tv/", "On TV now")}{link("/hallmark/", "Hallmark tonight")}</nav>'
            f'{vibe_navs}'
            f'<p class="muted small">Best by decade</p><nav class="pills wrapline" aria-label="By decade">'
            f'{"".join(link(p, t) for p, t in decades)}</nav>'
            '<p class="muted small"><a href="/movies/">Every Christmas movie, A–Z →</a></p></section>')


def list_page(path: str, heading: str, ranked: list[dict], updated: str, season: int, links: str = "") -> str:
    is_svc = path.startswith("/streaming/")
    if is_svc:
        label = SERVICE_LABELS[path.split("/")[2]]
        h1 = f"Christmas movies on {label}" if label != "Free" else "Free Christmas movies to stream"
        title = (f"Best Christmas Movies on {label} ({season}), Ranked" if label != "Free"
                 else f"Free Christmas Movies to Stream ({season}), Ranked")
        lede = (f"All {len(ranked)} Christmas movies streaming on {label} in the US right now, best first. "
                f"Checked {e(updated)}; December catalogs change fast, so check before you settle in."
                if label != "Free" else
                f"All {len(ranked)} Christmas movies you can stream free (with ads) in the US right now, best first. Checked {e(updated)}.")
    else:
        plain = heading.lower()
        for name in KEEP_CASE:
            plain = re.sub(rf"(?<![\w-]){re.escape(name.lower())}(?![\w])", name, plain)
        h1, title = f"Best {plain}", f"Best {heading}, Ranked ({season})"
        lede = f"All {len(ranked)} {plain} ranked by Picks Score, with where to stream each one in the US."
        if heading[:4].isdigit():   # decade lists: "Best 1990s Christmas movies", "All 212 ... from the 1990s"
            lede = (f"All {len(ranked)} Christmas movies from the {heading[:5]}, ranked by Picks Score, "
                    "with where to stream each one in the US.")
    on_tv_link = ' <a href="/hallmark/">What\'s on Hallmark tonight →</a>' if path == vibe_path("hallmark") else ""
    top =", ".join(m["title"] for m in ranked[:3])
    desc = clip(f"{lede.split('.')[0]}. Top picks: {top}.")
    grid = "".join(card(m, "open-list", rank=i) for i, m in enumerate(ranked[:LIST_MAX], 1))
    more = (f'<p class="muted small">Showing the top {LIST_MAX} of {len(ranked)}. '
            f'<a href="/#browse">Search and filter all of them →</a></p>' if len(ranked) > LIST_MAX else "")
    body = f"""<main>
<section class="hero wrap">
  <h1>{e(h1)}</h1>
  <p>{lede}{on_tv_link}</p>
</section>
<section class="wrap"><div class="grid">{grid}</div>{more}</section>
{links}
</main>"""
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": h1, "item": f"{BASE_URL}{path}"}]}
    full = f"{title} · North Pole Picks"
    return page(full if len(full) <= TITLE_MAX else title, desc, path, body, jsonld=[item_list(ranked, h1), crumbs])


# -- A–Z index: /movies/ and /movies/<letter>/ ---------------------------------------------------
# The home page renders only the top cards; the rest load with JavaScript. Without these pages,
# hundreds of movie pages had no plain link anywhere on the site, and Google rarely indexes orphans.
ARTICLES = ("the ", "a ", "an ")


def _picks(m: dict) -> int:
    """Picks Score for sorting, unscored last (a real score of 0 still counts)."""
    p = (m.get("score") or {}).get("picks")
    return -1 if p is None else p


def sort_title(t: str) -> str:
    # leading punctuation doesn't decide the letter: 'Twas the Night... is under T, #Xmas under X
    t = re.sub(r"^[^\w]+", "", t.lower().strip()) or t.lower().strip()
    for a in ARTICLES:
        if t.startswith(a) and len(t) > len(a):
            return t[len(a):]
    return t


def az_key(t: str) -> str:
    """'a'..'z' for Latin titles (articles skipped: The Santa Clause is under S), 'other' for the rest."""
    c = unicodedata.normalize("NFKD", sort_title(t))[:1]
    return c if "a" <= c <= "z" else "other"


CURRENT = ' aria-current="page"'
AZ_LABEL = lambda k: "#" if k == "other" else k.upper()


def az_groups(movies: list[dict], today: date) -> dict[str, list[dict]]:
    out: dict[str, list[dict]] = {}
    for m in sorted((m for m in movies if not thin(m, today)), key=lambda m: (sort_title(m["title"]), m.get("year") or 0)):
        out.setdefault(az_key(m["title"]), []).append(m)
    return dict(sorted(out.items(), key=lambda kv: (kv[0] == "other", kv[0])))


def az_nav(groups: dict[str, list[dict]], here: str = "") -> str:
    return ('<nav class="pills wrapline az" aria-label="Movies by letter">' + "".join(
        f'<a class="pill" href="/movies/{k}/"{CURRENT if k == here else ""}>{AZ_LABEL(k)}</a>'
        for k in groups) + "</nav>")


def az_row(m: dict) -> str:
    sv = group_plans(streams(m))
    bits = [str(m["year"])] if m.get("year") else []
    bits += [rating] if (rating := card_rating(m)) else []
    bits += [", ".join(x["name"] for x in sv[:2])] if sv else []
    return (f'<li><a href="/movie/{e(m["id"])}/">{e(m["title"])}</a> <span class="muted">{e(" · ".join(bits))}</span></li>')


def az_index_page(groups: dict[str, list[dict]], links: str = "") -> str:
    total = sum(len(v) for v in groups.values())
    rows = "".join(f'<li><a href="/movies/{k}/">{AZ_LABEL(k)}</a> <span class="muted">{len(v):,} movies</span></li>'
                   for k, v in groups.items())
    body = f"""<main>
<section class="hero wrap">
  <h1>Every Christmas movie, A–Z</h1>
  <p>All {total:,} Christmas movies on North Pole Picks by title, with their Picks Score and where they stream.
  Titles skip "The" and "A", so The Santa Clause is under S.</p>
  {az_nav(groups)}
</section>
<section class="wrap"><ul class="azlist letters">{rows}</ul></section>
{links}
</main>"""
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": "Every Christmas movie, A–Z", "item": f"{BASE_URL}/movies/"}]}
    return page("Every Christmas Movie, A–Z · North Pole Picks",
                f"All {total:,} Christmas movies from A to Z, each with its Picks Score and where to stream it in the US.",
                "/movies/", body, jsonld=crumbs)


def az_page(k: str, ms: list[dict], groups: dict[str, list[dict]]) -> str:
    label = AZ_LABEL(k)
    head = f"Christmas movies starting with {label}" if k != "other" else "Christmas movies starting with a number or symbol"
    top = ", ".join(m["title"] for m in ms[:3])
    body = f"""<main>
<section class="hero wrap">
  <h1>{e(head)}</h1>
  <p>{len(ms):,} movies, A–Z, with their Picks Score and where they stream in the US.</p>
  {az_nav(groups, k)}
</section>
<section class="wrap"><ul class="azlist">{"".join(az_row(m) for m in ms)}</ul>
<p class="muted small"><a href="/movies/">All letters</a> · <a href="/#browse">Search and filter every movie →</a></p></section>
</main>"""
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": "Every Christmas movie, A–Z", "item": f"{BASE_URL}/movies/"},
        {"@type": "ListItem", "position": 3, "name": label, "item": f"{BASE_URL}/movies/{k}/"}]}
    title = f"Christmas Movies Starting With {label} · North Pole Picks" if k != "other" else "Christmas Movies, 0–9 & More · North Pole Picks"
    return page(title, clip(f"{head}: {len(ms):,} movies with Picks Scores and where to stream them, including {top}."),
                f"/movies/{k}/", body, jsonld=crumbs)


def not_found_page() -> str:
    return page("Not found · North Pole Picks", "That page isn't on the list.", "/404", noindex=True, body=
                '<main class="wrap prose"><h1>That one\'s not on the list.</h1><p><a href="/">Browse every Christmas movie →</a></p></main>')


def removed_page(path: Path = ROOT / "data" / "curation.json") -> str:
    """/removed/: every movie we took off the site on purpose, and why (curation "exclude" + "exclude_why").

    Hidden: not linked anywhere, not in the sitemap, noindex. It's Brent's reference, so the reasons
    survive after a removed movie drops out of the dataset on the next refresh."""
    cur = json.loads(path.read_text())
    why = cur.get("exclude_why", {})
    rows = "".join(f'<li><a href="https://www.themoviedb.org/movie/{i}" rel="nofollow">TMDB {i}</a> · '
                   f'{escape(why.get(str(i), "no reason recorded"))}</li>' for i in cur.get("exclude", []))
    return page("Removed movies · North Pole Picks", "Movies taken off the list on purpose, and why.", "/removed/",
                noindex=True, body=f'<main class="wrap prose"><h1>Removed movies</h1><p class="muted">'
                f'{len(cur.get("exclude", []))} movies we took off the site on purpose, newest last. Hidden page: not '
                f'linked and not in search. Edit <code>data/curation.json</code> (exclude + exclude_why) to change it.</p>'
                f'<ol>{rows}</ol></main>')


def load_aliases(path: Path = ROOT / "data" / "curation.json") -> dict[str, list[str]]:
    """Extra search titles by TMDB id (data/curation.json "aliases"): US release titles and the like."""
    try:
        raw = json.loads(path.read_text()).get("aliases", {})
    except FileNotFoundError:   # a typo in the JSON must fail the build, not quietly empty the page
        return {}
    return {k: v for k, v in raw.items() if not k.startswith("_") and isinstance(v, list)}


def client_json(movies: list[dict], aliases: dict[str, list[str]] | None = None) -> str:
    """Only what the filters need: about 150 bytes a movie. "a" holds other titles to search by
    (the original-language title, e.g. 東京ゴッドファーザーズ, plus curated aliases); never shown."""
    aliases = aliases or {}
    rows = []
    for m in movies:
        other = [t for t in (m.get("original_title"), *aliases.get(str(m.get("tmdb_id")), [])) if t and t != m["title"]]
        row = {"id": m["id"], "t": m["title"], "y": m["year"], "rt": m["runtime"], "c": m.get("certification"),
               "p": m["poster"], "s": (m.get("score") or {}).get("picks"), "pop": hot(m), "v": m["vibes"],
               "w": services(m), "x": bool(m.get("secretly"))}
        if not row["w"] and m.get("on_tv"):
            row["tv"] = m["on_tv"]   # app.js: same "📺 CBS · Dec 12" label as card()
        elif not row["w"] and (sub := other_service(m)):
            row["o"] = sub   # app.js names that subscription (Hallmark+, MGM+...)
        elif not row["w"] and rent_or_buy(m):
            row["b"] = 1   # app.js shows "Rent or buy" instead of a blank slot
        if other:
            row["a"] = " ".join(other)
        if rating := card_rating(m):
            row["g"] = rating
        if m.get("top_pick"):
            row["tp"] = 1
        if m.get("is_new"):
            row["nw"] = 1   # app.js shows the "New" tag (premiered this season)
        rows.append(row)
    return json.dumps(rows, separators=(",", ":"), ensure_ascii=False)


def data_updated(runlog: Path = ROOT / "data" / "runs.jsonl") -> str | None:
    """The date of the last data refresh that didn't fail, from the run log."""
    try:
        lines = runlog.read_text().splitlines()
    except OSError:
        return None
    for line in reversed(lines):
        try:
            entry = json.loads(line)
        except ValueError:
            continue
        if entry.get("status") != "failed" and entry.get("at"):
            return date.fromisoformat(entry["at"][:10]).strftime("%b %-d, %Y")
    return None


def movie_ranks(movies: list[dict], lists: list[tuple[str, str, list[dict]]]) -> dict[str, list[tuple[str, str, int, int]]]:
    """movie id -> [("", "Christmas movies on North Pole Picks", rank, total), (list path, list name, rank, total), ...].
    Only scored movies are ranked; list ranks follow each list page's own order."""
    # Secretly Christmas movies (Die Hard) are ranked apart, as on the home page: until Dec 7 Die Hard was
    # "#1 of 2,598 Christmas movies" on its page while It's a Wonderful Life is #1 on the home page.
    # No overall "#37 of 2,500": the site is for finding a movie, not a leaderboard (Brent, Dec 7).
    # Each best-of list page still ranks its own movies, and the movie page says where it stands there.
    out: dict[str, list] = {}
    for path, heading, ranked in lists:
        rs = [m for m in ranked if (m.get("score") or {}).get("picks") is not None]
        label = (f"Christmas movies on {SERVICE_LABELS[path.split('/')[2]]}" if path.startswith("/streaming/") else heading)
        if label == "Christmas movies on Free":
            label = "Free Christmas movies to stream"
        for i, m in enumerate(rs, 1):
            out.setdefault(m["id"], []).append((path, label, i, len(rs)))
    return out


def build(records: list[dict], out: Path = DIST, updated: str | None = None, games: dict | None = None,
          today: date | None = None) -> int:
    movies = [m for m in records if m.get("featured", True)]
    movies.sort(key=lambda m: (_picks(m), m["popularity"]), reverse=True)
    mark_tiers(movies)
    updated = updated or data_updated() or date.today().strftime("%b %-d, %Y")
    today = today or seasons.today_us()
    from . import ontv   # lazy: ontv imports site. The "on TV right now" page (data/airings.json, refreshed twice a day)
    tv_now = airings.load()
    # A build for a given day (tests, rebuilds) reads TV as of that day's noon ET; a normal build reads now.
    now = (datetime.now(timezone.utc) if today is None or today == seasons.today_us() else
           datetime(today.year, today.month, today.day, 12, tzinfo=ET).astimezone(timezone.utc))
    on_tv = next_on_tv(tv_now.get("airings", []), now)
    for m in movies:   # in memory, like top_pick: every card and movies.json read the same flag
        m["is_new"] = seasons.is_new(m, today)
        m["on_tv"] = None if services(m) else on_tv.get(m["id"])
    season, archive = seasons.current_season(today), seasons.archive_seasons(movies, today)
    games = load_games() if games is None else games
    by_id = {m["id"]: m for m in movies}
    alike = similar(movies)
    with_game = [m for m in movies if games.get(m["id"])]
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SRC, out)
    (out / "index.html").write_text(index_page(movies, updated, today))
    (out / "new").mkdir(exist_ok=True)
    moves = changes.recent(changes.load(ROOT / "data" / "changes.json"), today)
    gone = [x | {"change": "leaving"} for x in leaving.upcoming(leaving.load(ROOT / "data" / "leaving.json"), today)]
    moves_by: dict[int, list[dict]] = {}
    for x in gone + moves:
        moves_by.setdefault(x["tmdb_id"], []).append(x)
    (out / "new" / "index.html").write_text(new_page(movies, today, archive, moves, gone))
    for y in archive:
        (out / "new" / str(y)).mkdir(parents=True, exist_ok=True)
        (out / "new" / str(y) / "index.html").write_text(season_page(movies, y, season, archive))
    (out / "movies.json").write_text(client_json(movies, load_aliases()))
    (out / "about").mkdir(exist_ok=True)
    (out / "about" / "index.html").write_text(about_page())
    (out / "404.html").write_text(not_found_page())
    (out / "removed").mkdir(parents=True, exist_ok=True)
    (out / "removed" / "index.html").write_text(removed_page())
    (out / "drinking-games").mkdir(exist_ok=True)
    (out / "drinking-games" / "index.html").write_text(games_page(with_game))
    links = browse_links(movies)   # the same footer of list links on every list page and the A–Z index
    targets = list_targets(movies)
    for path, heading, ranked in targets:
        d = out / path.strip("/")
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(list_page(path, heading, ranked, updated, season, links))
    groups = az_groups(movies, today)
    (out / "movies").mkdir(exist_ok=True)
    (out / "movies" / "index.html").write_text(az_index_page(groups, links))
    for k, ms in groups.items():
        (out / "movies" / k).mkdir(exist_ok=True)
        (out / "movies" / k / "index.html").write_text(az_page(k, ms, groups))
    (out / "on-tv").mkdir(exist_ok=True)
    from . import hallmark   # /hallmark/: the Hallmark channels' schedule (research TV facts + airings.json)
    research_tv = hallmark.load_research()   # /on-tv/ shows its Hallmark and Great American Family rows too
    (out / "on-tv" / "index.html").write_text(ontv.ontv_page(movies, tv_now, today, research_tv))
    (out / "hallmark").mkdir(exist_ok=True)
    (out / "hallmark" / "index.html").write_text(hallmark.hallmark_page(movies, tv_now, research_tv, today))
    from . import quiz   # lazy: quiz imports site. The Matchmaker quiz: dist/quiz.json + /match/ (site/match.js runs it)
    qdata = quiz.quiz_json(movies)
    (out / "quiz.json").write_text(qdata)
    (out / "match").mkdir(exist_ok=True)
    (out / "match" / "index.html").write_text(quiz.match_page(qdata, targets))
    ranks = movie_ranks(movies, targets)
    extras = research.build(movies, today=today)
    hubs = research.place_pages(movies, extras)
    places = {s: lab for s, lab, _ in hubs}
    summary = [(s, lab, len(ms)) for s, lab, ms in hubs]
    if hubs:
        (out / "set-in").mkdir(exist_ok=True)
        (out / "set-in" / "index.html").write_text(places_index_page(summary))
        for s, lab, ms in hubs:
            (out / "set-in" / s).mkdir(exist_ok=True)
            (out / "set-in" / s / "index.html").write_text(place_page(s, lab, ms, season, summary))
    tv_checked = research.checked_label()
    for m in movies:
        d = out / "movie" / m["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(movie_page(m, updated, [by_id[i] for i in alike[m["id"]]], games.get(m["id"]), today,
                                                 moves_by.get(m["tmdb_id"]), ranks.get(m["id"]), extras.get(m["id"]),
                                                 places, tv_checked))
    urls = ([f"{BASE_URL}/", f"{BASE_URL}/match/", f"{BASE_URL}/on-tv/", f"{BASE_URL}/hallmark/", f"{BASE_URL}/new/", f"{BASE_URL}/about/", f"{BASE_URL}/drinking-games/"]
            + [f"{BASE_URL}/new/{y}/" for y in archive] + [f"{BASE_URL}{p}" for p, _, _ in targets]
            + [f"{BASE_URL}/movies/"] + [f"{BASE_URL}/movies/{k}/" for k in groups]
            + ([f"{BASE_URL}/set-in/"] + [f"{BASE_URL}/set-in/{s}/" for s, _, _ in summary] if summary else [])
            + [f"{BASE_URL}/movie/{m['id']}/" for m in movies if not thin(m, today)])
    stamp = today.isoformat()   # every page is rebuilt from the daily data refresh
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                     + "".join(f"<url><loc>{u}</loc><lastmod>{stamp}</lastmod></url>" for u in urls) + "</urlset>\n")
    return len(movies)
