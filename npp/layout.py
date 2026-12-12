"""Shared building blocks for every page: settings, the page shell and nav, posters, cards, ratings and
where-to-watch helpers. Page modules (home, movie_page, list_pages, ...) import from here; npp/site.py builds dist/."""
from __future__ import annotations

import hashlib
import json
import math
import re
from collections import Counter
from datetime import date, datetime, timedelta, timezone
from html import escape
from pathlib import Path
from urllib.parse import quote_plus

try:
    from zoneinfo import ZoneInfo
    ET = ZoneInfo("America/New_York")
except Exception:  # no tz database: fixed EST is close enough in Nov-Jan
    ET = timezone(timedelta(hours=-5))

from . import catalog, leaving, seasons
from .icons import icon


ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "site"
DIST = ROOT / "dist"
SETTINGS = json.loads((ROOT / "site.json").read_text())
BASE_URL = SETTINGS["base_url"]
IMG = "https://image.tmdb.org/t/p"


def asset(name: str) -> str:
    """/app.js?v=<content hash>: CSS and JS are cached for a year (immutable), so every change gets a new URL."""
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
    # Where Hallmark, Lifetime and GAF fans actually watch (Brent, Dec 9 2026): Hallmark's own subscription (on Amazon
    # and Apple as "Hallmark+ ... Channel" and "Hallmark TV Amazon Channel", the same catalog) and the two live-TV
    # bundles that carry those channels on demand. JustWatch lists Hallmark+ for ~420 of our movies, Philo ~680, fubo ~730.
    ("hallmark-plus", "Hallmark+", ("hallmark+", "hallmark tv")),
    ("philo", "Philo", ("philo",)),
    ("fubo", "fubo", ("fubotv", "fubo")),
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
    scale = hot_scale(movies)
    for m in movies:
        p = (m.get("score") or {}).get("picks")
        m["top_pick"] = bool(cut is not None and p is not None and p >= cut and not m.get("secretly"))
        m["hot"] = hot_value(m, scale)


def _tmdb_votes(m: dict) -> int:
    return ((m.get("ratings") or {}).get("tmdb") or {}).get("votes") or 0


def hot_scale(movies: list[dict]) -> tuple[float, float]:
    """The catalog's top popularity and top vote count (log scale) that "Most popular" is measured against."""
    return (math.log1p(max((m.get("popularity") or 0 for m in movies), default=0)) or 1,
            math.log1p(max((_tmdb_votes(m) for m in movies), default=0)) or 1)


def hot_value(m: dict, scale: tuple[float, float]) -> int:
    top_pop, top_votes = scale
    return round(500 * (math.log1p(m.get("popularity") or 0) / top_pop + math.log1p(_tmdb_votes(m)) / top_votes))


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
    """A subscription outside the 1-tap services (Criterion Channel, MGM+, UP Faith & Family...), by name, for
    movies services() has nothing for. Without it, a movie streaming on Hallmark+ was labelled "Rent or buy"."""
    p = m.get("providers") or {}
    paid = [x for x in p.get("flatrate", []) if service_key(x["name"]) is None]
    paid += [x for x in p.get("ads", []) if service_key(x["name"]) is None and not is_free(x)]
    paid.sort(key=lambda x: x["name"].lower().startswith(LIVE_TV))   # stable: keeps TMDB's order otherwise
    return group_plans(paid)[0]["name"] if paid else None


def with_year(m: dict) -> str:
    """'Elf (2003)', or just the title when the year is unknown (never 'Elf (None)')."""
    return f"{m['title']} ({m['year']})" if m.get("year") else m["title"]


_ni = lambda name: icon(name, "ni") + " "   # a line icon: beside the label, above it in the phone menu (no emoji, Brent Dec 12)
NAV = (("/on-tv/", _ni("tv") + '<span class="lg">On TV now</span><span class="sm">On TV</span>', ""), ("/new/", _ni("new") + "New", ""),
       ("/#browse", _ni("browse") + "Browse", ' class="nb"'), ("/drinking-games/", _ni("mug") + "Games", ' aria-label="Drinking games"'),
       ("/how-we-score/", _ni("star") + '<span class="lg">How we score</span><span class="sm">Scoring</span>', ""))


def nav(path: str) -> str:
    """The header links, with aria-current on the section you're in (styled as selected)."""
    here = lambda href: path == "/" if href == "/#browse" else path.startswith(href)
    cur = ' aria-current="page"'
    return "".join(f'<a href="{href}"{extra}{cur if here(href) else ""}>{label}</a>' for href, label, extra in NAV)


# Headings are "embroidered" in style.css (a striped fill clipped to the letters), which would turn an emoji into a
# striped blob. Emoji in an <h1> or <h2> are wrapped so they keep their own colors.
_HEADING = re.compile(r"(<h[12][^>]*>)(.*?)(</h[12]>)", re.S)
_HEADING_TEXT = re.compile(r"(^|>)([^<]+)")
_EMOJI = re.compile("((?:[\U0001F000-\U0001FAFF\u2600-\u27BF\u2B00-\u2BFF\u23E9-\u23FF][\uFE0F\u200D\U0001F3FB-\U0001F3FF]*)+)")


def emoji_safe_headings(body: str) -> str:
    wrap = lambda t: t.group(1) + _EMOJI.sub(r'<span class="emo">\1</span>', t.group(2))
    return _HEADING.sub(lambda h: h.group(1) + _HEADING_TEXT.sub(wrap, h.group(2)) + h.group(3), body)


_OPENS_ON_HERO = re.compile(r'\s*<main[^>]*>\s*<section class="hero')
# The knit colour a page opens on. It is also the phone's status-bar colour and the colour above the page when it is
# pulled down, so the sweater reaches the very top of an iPhone (Brent, Dec 12, 2026). Safari 26 on iOS ignores
# theme-color and tints its bars from the body's background colour, so the page carries the colour as --tint for the
# body too; ui.js then follows the scroll (the knit at the top, the footer's knit at the bottom).
KNIT_RED, FELT_GREEN = "#B3122B", "#0F4A30"
_HERO_YARN = {"h-thanksgiving": "#8A4B1E", "h-hanukkah": "#1F3157"}


def top_color(body: str) -> str | None:
    """The opening knit panel's colour, or None for a page that opens on the green felt."""
    if not (m := _OPENS_ON_HERO.match(body)):
        return None
    tag = body[m.start(): body.index(">", m.end())]
    return next((c for k, c in _HERO_YARN.items() if k in tag), KNIT_RED)


def ld_json(data: dict) -> str:
    """JSON for a <script> block: "<" escaped so a title like "</script>" can't end the block."""
    return json.dumps(data, ensure_ascii=False).replace("<", "\\u003c")


# A knit panel's toy (the t-<name> class on a hero) is a real picture, not part of the panel's background, so it can cast a
# shadow and pop in when the page opens (Brent, Dec 12, 2026: "add shadow and animate more"; style.css .htoy). Its size
# comes from the file, so nothing jumps while it loads, and --toy-r (height / width) lets the title make room for it.
_HERO_TOY = re.compile(r'<section class="(hero wrap[^"]*?\bt-([A-Za-z]+)\b[^"]*)"([^>]*)>')


def _webp_size(path: Path) -> tuple[int, int] | None:
    b = path.read_bytes()[:30]
    kind = b[12:16]
    if kind == b"VP8X":
        return 1 + int.from_bytes(b[24:27], "little"), 1 + int.from_bytes(b[27:30], "little")
    if kind == b"VP8 ":
        return int.from_bytes(b[26:28], "little") & 0x3FFF, int.from_bytes(b[28:30], "little") & 0x3FFF
    if kind == b"VP8L":
        bits = int.from_bytes(b[21:25], "little")
        return (bits & 0x3FFF) + 1, ((bits >> 14) & 0x3FFF) + 1
    return None


def hero_toys(body: str) -> str:
    def put(m: re.Match) -> str:
        f = SRC / "toys" / f"{m.group(2)}.webp"
        size = _webp_size(f) if f.is_file() else None
        if not size or "style=" in m.group(3):
            return m.group(0)
        w, h = size
        return (f'<section class="{m.group(1)}"{m.group(3)} style="--toy-r:{h / w:.3f}">'
                f'<img class="htoy" src="/toys/{m.group(2)}.webp" width="{w}" height="{h}" alt="" decoding="async">')
    return _HERO_TOY.sub(put, body)


# The first page of each visit opens gift-wrapped (Brent, Dec 12, 2026; style.css "Unwrap"). The script runs as the body
# starts, before the first paint, and only turns the wrapper on once per visit (sessionStorage: nothing leaves the
# device) and never with reduced motion. It takes the wrapper away itself, so nothing depends on another file loading.
GIFTWRAP = (
    '<div class="giftwrap" aria-hidden="true" hidden><i class="gw-half gw-l"></i><i class="gw-half gw-r"></i>'
    '<i class="gw-band"></i><svg class="gw-bow" viewBox="0 0 200 140" width="200" height="140">'
    '<g class="gw-tails"><path d="M93 76 66 134l15-6 8 11 15-60z" fill="#C9951F"/><path d="m107 76 27 58-15-6-8 11-15-60z" fill="#D9A52C"/></g>'
    '<g class="gw-loop-l"><path d="M100 70C70 18 16 24 28 62c9 30 50 24 72 8z" fill="#E0AE38"/>'
    '<path d="M100 70C80 42 48 42 50 60c2 16 30 16 50 10z" fill="#B9861C"/><path d="M40 44c8-10 24-12 38-4" fill="none" stroke="#F7D77A" stroke-width="4" stroke-linecap="round"/></g>'
    '<g class="gw-loop-r"><path d="M100 70c30-52 84-46 72-8-9 30-50 24-72 8z" fill="#E0AE38"/>'
    '<path d="M100 70c20-28 52-28 50-10-2 16-30 16-50 10z" fill="#B9861C"/><path d="M160 44c-8-10-24-12-38-4" fill="none" stroke="#F7D77A" stroke-width="4" stroke-linecap="round"/></g>'
    '<g class="gw-knot"><rect x="85" y="55" width="30" height="31" rx="10" fill="#D19B26"/><path d="M91 62c4-3 12-3 17 0" fill="none" stroke="#F7D77A" stroke-width="3" stroke-linecap="round"/></g>'
    '</svg></div>'
    '<script>try{if(!sessionStorage.getItem("npp:opened")&&!matchMedia("(prefers-reduced-motion: reduce)").matches)'
    '{sessionStorage.setItem("npp:opened","1");var h=document.documentElement,g=h.querySelector(".giftwrap");'
    'g.hidden=false;h.classList.add("unwrap");setTimeout(function(){h.classList.remove("unwrap");g.hidden=true},2200)}}'
    'catch(e){}</script>')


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
    body = hero_toys(body)
    lds = jsonld if isinstance(jsonld, list) else [jsonld] if jsonld else []
    ld = "".join(f'<script type="application/ld+json">{ld_json(x)}</script>' for x in lds)
    # A page that opens on a knit panel runs it to the top of the screen, under the header and the iPhone's status bar
    knit = top_color(body)
    over = f' class="overhero" style="--tint:{knit};background-color:{knit}"' if knit else ""
    return f"""<!doctype html>
<html lang="en"{over}>
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
{'<meta name="robots" content="noindex">' if noindex else f'<link rel="canonical" href="{BASE_URL}{path}">'}
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{BASE_URL}{path}"><meta property="og:type" content="{og_type}">{og}
<meta name="theme-color" content="{knit or FELT_GREEN}">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="apple-touch-icon" href="/apple-touch-icon.png">
<link rel="manifest" href="/site.webmanifest">
<link rel="preconnect" href="https://image.tmdb.org">
<link rel="preload" href="/fonts/fredoka.woff2" as="font" type="font/woff2" crossorigin>
<link rel="preload" href="/fonts/outfit.woff2" as="font" type="font/woff2" crossorigin>
<link rel="stylesheet" href="{asset("style.css")}">{head}
{ld}
</head>
<body>
{GIFTWRAP}
<a class="skip" href="#main">Skip to content</a>
<header class="top"><div class="wrap">
  <a class="brand" href="/">North Pole <b>Picks</b></a>
  <nav id="menu" aria-label="Main">{nav(path)}</nav>
</div></header>
{emoji_safe_headings(body).replace('<main', '<main id="main"', 1)}
<footer class="foot"><div class="wrap">
  <p>North Pole Picks is a free guide to Christmas movies. No cookies, no ads.
  <a href="/movies/">Every movie, A–Z</a> · <a href="/new/">New this year</a> · <a href="/how-we-score/">How we score</a></p>
  <p><a href="/about/">About</a> · <a href="/about/#contact">Contact / report a problem</a> · <a href="/privacy/">Privacy</a></p>
  <p class="credits"><a class="tmdb" href="https://www.themoviedb.org" aria-label="The Movie Database (TMDB)"><img
  src="/tmdb.svg"
  width="120" height="16" alt="TMDB" loading="lazy"></a>
  Movie data and images from <a href="https://www.themoviedb.org">TMDB</a>. Streaming availability from
  <a href="https://www.justwatch.com">JustWatch</a>. Critics scores via <a href="https://www.wikidata.org">Wikidata</a>.
  {imdb_credit()}  This product uses the TMDB API but is not endorsed or certified by TMDB.</p>
</div></footer>
<script>window.NPP_ANALYTICS={json.dumps(SETTINGS["analytics"])}</script>
<script src="{asset("track.js")}" defer></script>
<script src="{asset("scroll.js")}" defer></script>
<script src="{asset("ui.js")}" defer></script>
{scripts}
</body>
</html>
"""


# -- pages --------------------------------------------------------------------------------------
UNSCORED_LABEL = "Not scored yet"   # same words in site/app.js and site/match.js
FEW_RATINGS_LABEL = "Not enough ratings yet"   # a score exists but rests on a handful of votes; same words in site/match.js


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
        hows = [(m.get("premiere") or {}).get("how") or "other", (seasons.then_debut(m) or {}).get("how")]
        how = f' data-how="{e(" ".join(dict.fromkeys(h for h in hows if h)))}"'   # two debuts: both filter chips
    # Only new releases get a corner tag. The gold tree patch for Top picks is gone (Brent, Dec 12, 2026: it read as random).
    badge = '<span class="score new" title="New this season">New</span>' if m.get("is_new") else ""
    stars = (f'<p class="stars">{e(rating)}</p>' if (rating := card_rating(m)) else
             f'<p class="stars unscored">{UNSCORED_LABEL}</p>' if seasons.unscored(m) else "")
    return (f'<a class="card" href="/movie/{e(m["id"])}/" data-id="{e(m["id"])}" data-track="{e(track)}" data-movie="{e(m["id"])}"{how}>'
            f'<div class="art">{poster(m["poster"], m["title"], year=m.get("year"), key=m["id"])}{badge}</div>'
            f'<h3>{f"<span class=rank>{rank}.</span> " if rank else ""}{e(m["title"])}</h3><p class="meta">{e(meta_line(m) if meta is None else meta)}</p>{stars}{on}</a>')


def release_card(m: dict, today: date, track: str = "open-new") -> str:
    return card(m, track, meta=seasons.premiere_label(m, today), today=today)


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


def short_date(iso: str) -> str:
    d = date.fromisoformat(iso)
    return f"{d:%b} {d.day}"


def thin(m: dict, today: date | None = None) -> bool:
    """Nothing to show yet: no score, nowhere to watch, not in theaters. These pages stay up for visitors
    but are kept out of Google (noindex, not in the sitemap) until they have something to offer."""
    p = m.get("providers") or {}
    return ((m.get("score") or {}).get("picks") is None
            and not any(p.get(k) for k in ("flatrate", "free", "ads", "rent", "buy"))
            and not theater_row(m, today or seasons.today_us()))


def movie_title(m: dict) -> str:
    """'Elf (2003): Where to Watch & Stream · North Pole Picks', shortened so Google shows the start in full:
    the brand goes first, then '& Stream', so the movie and 'Where to Watch' always survive."""
    core = f"{with_year(m)}: Where to Watch"
    for t in (f"{core} & Stream · North Pole Picks", f"{core} · North Pole Picks", f"{core} & Stream"):
        if len(t) <= TITLE_MAX:
            return t
    return core


TITLE_MAX = 60   # Google cuts search titles at about 60 characters


def item_list(movies: list[dict], name: str) -> dict:
    """schema.org ItemList, so search engines read a release list as a list of movies."""
    return {"@context": "https://schema.org", "@type": "ItemList", "name": name, "itemListElement": [
        {"@type": "ListItem", "position": i, "url": f"{BASE_URL}/movie/{m['id']}/"} for i, m in enumerate(movies[:100], 1)]}


LEAVING_CREDIT = (f'Leaving dates from the <a href="{leaving.CREDIT_URL}" rel="noopener">{leaving.CREDIT_NAME}</a>.')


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


def _picks(m: dict) -> int:
    """Picks Score for sorting, unscored last (a real score of 0 still counts)."""
    p = (m.get("score") or {}).get("picks")
    return -1 if p is None else p


# -- the search + filters bar: the home page, the holiday pages and every list page share it (site/app.js) --------
HOME_SORTS = (("popular", "Most popular"), ("picks", "Picks Score"), ("new", "Newest"), ("old", "Oldest"), ("az", "A–Z"))
# A list page opens on its own ranking ("rank" = the order in its order.json), so "Picks Score" would repeat it
# finder(prune=True): a pill must match at least this many movies, and fewer than this share of the list
PRUNE_MIN_MOVIES, PRUNE_MAX_SHARE, PRUNE_MIN_PILLS = 3, 0.9, 2
LIST_SORTS = (("rank", "Ranked"), ("popular", "Most popular"), ("new", "Newest"), ("old", "Oldest"), ("az", "A–Z"))


def finder(movies: list[dict], *, placeholder: str, panels: tuple[str, ...] = ("svc", "type", "mood", "story"),
           quick: bool = True, sorts: tuple[tuple[str, str], ...] = HOME_SORTS, cls: str = "", prune: bool = False) -> str:
    """The <section id="browse"> bar app.js drives. Only the filters some movie in `movies` has are offered:
    a dropdown with nothing to pick is left out. The first sort is the page's default.
    prune (list pages): offer only the kind/mood/story pills that actually narrow the list, and drop a
    dropdown left with fewer than PRUNE_MIN_PILLS of them (on /best/hallmark/ "Cozy" matches 494 of 496)."""
    counts = Counter(v for m in movies for v in m["vibes"])
    have = {k for m in movies for k in services(m)}
    useful = (lambda v: PRUNE_MIN_MOVIES <= counts[v] < PRUNE_MAX_SHARE * len(movies)) if prune else (lambda v: counts[v] > 0)

    def vibe_pills(tags) -> str:
        shown = [v for v in tags if useful(v)]
        if prune and len(shown) < PRUNE_MIN_PILLS:
            return ""
        return "".join(f'<button class="pill" type="button" aria-pressed="false" data-vibe="{v}">{e(VIBE_LABELS[v])}</button>'
                       for v in shown)
    origins = vibe_pills(v for v in VIBE_ROWS[0][1] if v in ORIGIN_TAGS)
    styles = vibe_pills(v for v in VIBE_ROWS[0][1] if v not in ORIGIN_TAGS)
    moods, stories = vibe_pills(VIBE_ROWS[1][1]), vibe_pills(VIBE_ROWS[2][1])
    svc_pills = "".join(f'<button class="pill svc" type="button" aria-pressed="false" data-svc="{k}">{e(label)}</button>'
                        for k, label in SERVICE_LABELS.items() if k in have)

    def dropdown(key: str, label: str, inner: str, long: str = "") -> str:
        more = f'<span class="dd-long">{e(long)}</span>' if long else ""
        return (f'<details class="dd" data-dd="{key}"><summary><span class="dd-l">{e(label)}{more}</span>'
                f'<span class="n" aria-hidden="true"></span></summary><div class="dd-body">{inner}</div></details>')
    type_parts = "".join(f'<p class="dd-h">{h}</p><div class="pills wrapline vibes" role="group" aria-label="{h}">{p}</div>'
                         for h, p in (("Where it premiered", origins), ("Genre and style", styles)) if p)
    built = {
        "svc": svc_pills and dropdown("svc", "Streaming", '<p class="dd-note">Pick all you have. We remember them on this device.</p>'
                                      '<div class="pills wrapline svcs" role="group" aria-label="Streaming services">'
                                      '<button class="pill svc" type="button" aria-pressed="true" data-svc="">Anywhere</button>'
                                      f'{svc_pills}</div>'),
        "type": type_parts and dropdown("type", "Type", type_parts),
        "mood": moods and dropdown("mood", "Mood", f'<div class="pills wrapline vibes" role="group" '
                                   f'aria-label="Mood and who is watching">{moods}</div>', " & who's watching"),
        "story": stories and dropdown("story", "Story", f'<div class="pills wrapline vibes" role="group" '
                                      f'aria-label="What happens">{stories}</div>'),
    }
    panel = "".join(built[k] for k in panels)
    quick_pills = vibe_pills(QUICK_PICKS) if quick else ""
    options = "".join(f'<option value="{k}">{e(label)}</option>' for k, label in sorts)
    filters = (f'<button class="fbtn ftoggle" id="ftoggle" type="button" aria-expanded="false" aria-controls="fpanel">'
               f'{SLIDERS_ICON}Filters<span class="n" id="fcount" hidden></span></button>'
               '<div class="fpanel" id="fpanel" aria-label="Filters">'
               '<div class="fhead"><h2>Filters</h2><button class="linkbtn" type="button" data-clear>Clear all</button>'
               '<button class="fclose" id="fclose" type="button" aria-label="Close filters">×</button></div>'
               f'<div class="fbody">{panel}</div>'
               '<div class="ffoot"><button class="btn fshow" id="fshow" type="button">Show movies</button></div></div>') if panel else ""
    quick_row = (f'<div class="quick"><span class="qlabel" id="quick-label">Quick picks</span>'
                 f'<div class="pills vibes" role="group" aria-labelledby="quick-label">{quick_pills}</div></div>') if quick_pills else ""
    return f"""<section id="browse" class="wrap finder{f' {cls}' if cls else ''}">
  <div class="fbar">
    <input id="q" type="search" placeholder="{e(placeholder)}" aria-label="Search movies" autocomplete="off">
    {filters}
    <label class="sortby"><span>Sort</span><select id="sort">{options}</select></label>
  </div>
  {'<div class="fscrim" id="fscrim" hidden></div>' if panel else ""}
  {quick_row}
  <div class="active" id="active" aria-label="Filters in use" hidden></div>
</section>"""
