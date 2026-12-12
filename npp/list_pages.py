"""The ranked list pages: /best/<vibe>/, decades and /streaming/<service>/, plus the "browse all lists" block."""
from __future__ import annotations

import json
import re

from .score import SHELVES, shelf_order
from .layout import (
    BASE_URL, LIST_SORTS, SERVICE_LABELS, TITLE_MAX, VIBE_LABELS, VIBE_ROWS, asset, card, clip, decade_path, e, finder,
    item_list, page, service_path, services, vibe_path,
)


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
LIST_MAX = 100   # cards server-rendered per list page; app.js draws the rest when you filter or tap "Show more"
# Without JavaScript a list page looks as it always has: no search bar, no count, just the ranked cards
LIST_NOSCRIPT_CSS = "<noscript><style>.finder,.countrow{display:none!important}</style></noscript>"
SHELF_PATHS = {vibe_path(v) for v in SHELVES}


def list_targets(movies: list[dict]) -> list[tuple[str, str, list[dict]]]:
    """(path, heading, movies best first) for every list page with enough movies."""
    main = [m for m in movies if not m.get("secretly")]
    out = [(vibe_path(v), VIBE_TITLES[v], [m for m in main if v in m["vibes"]]) for v in LIST_VIBES]
    # TV-movie shelves rank movies against each other (score.shelf_order): their Picks Scores are nearly all the same
    out = [(p, h, shelf_order(ms) if p in SHELF_PATHS else ms) for p, h, ms in out]
    out += [(service_path(k), f"Christmas Movies on {label}", [m for m in main if k in services(m)])
            for k, label in SERVICE_LABELS.items()]
    out += [(decade_path(d), f"{d}s Christmas Movies", [m for m in main if d <= (m.get("year") or 0) < d + 10])
            for d in DECADES]
    return [t for t in out if len(t[2]) >= LIST_MIN]


# Featured lists, shown as fabric tiles above the plain links: (vibe, label, toy in site/toys/, fabric class in style.css)
FEATURED = (("hallmark", "Best Hallmark", "mug", "f-tartan"), ("comedy", "Comedies", "santa", "f-buffalo"),
            ("romance", "Romance", "holly", "f-velvet"), ("animated", "Animated", "snowman", "f-quilt"),
            ("classic", "Pre-1975 classics", "reel", "f-cord"), ("cozy", "Cozy", "stocking", "f-cable"),
            ("kids", "For kids", "ginger", "f-gingham"), ("santa", "Santa", "hat", "f-fairisle"))
# The toy on a list page's opening panel (style.css .t-<toy>); anything else gets the medal, a service the TV.
LIST_TOYS = {v: toy for v, _label, toy, _fab in FEATURED} | {
    "family": "tree", "musical": "bell", "theatrical": "ticket", "date-night": "holly", "magic": "star", "dogs": "stocking",
    "snowed-in": "snowman", "carol": "bell", "tearjerker": "ornamentGreen", "lifetime": "mug", "gaf": "mug", "short": "clapper"}


def list_toy(path: str) -> str:
    slug = path.split("/")[2]
    return "tv" if path.startswith("/streaming/") else LIST_TOYS.get(slug, "reel" if slug[:4].isdigit() else "medal")


def browse_links(movies: list[dict]) -> str:
    """Plain links to every list page, so search engines (and people without JS) can reach them."""
    targets = list_targets(movies)
    size = {p: len(ms) for p, _, ms in targets}
    tiles = "".join(
        f'<a class="tile {fab}" href="{vibe_path(v)}" data-track="open-tile"><i class="o3 o-{toy}" aria-hidden="true"></i>'
        f'<b>{e(label)}</b><span>{size[vibe_path(v)]:,} movies</span></a>'
        for v, label, toy, fab in FEATURED if vibe_path(v) in size)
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
            + (f'<nav class="tiles" aria-label="Featured lists">{tiles}</nav>' if tiles else "") +
            f'<p class="muted small">Streaming on</p><nav class="pills wrapline" aria-label="By streaming service">'
            f'{"".join(link(p, t) for p, t in svcs)}</nav>'
            '<p class="muted small">On TV</p><nav class="pills wrapline" aria-label="On TV">'
            f'{link("/on-tv/", "On TV now")}{link("/hallmark/", "Hallmark tonight")}</nav>'
            f'{vibe_navs}'
            f'<p class="muted small">Best by decade</p><nav class="pills wrapline" aria-label="By decade">'
            f'{"".join(link(p, t) for p, t in decades)}</nav>'
            '<p class="muted small">Other holidays</p><nav class="pills wrapline" aria-label="Other holidays">'
            f'{link("/thanksgiving/", "🦃 Thanksgiving")}{link("/hanukkah/", "🕎 Hanukkah")}</nav>'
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
        if path in SHELF_PATHS:
            lede = (f"All {len(ranked)} {plain}, ranked against each other: how viewers rate each one compared with "
                    "the rest of the channel's movies, and how many people have rated it. "
                    "Where to stream each one in the US.")
        if heading[:4].isdigit():   # decade lists: "Best 1990s Christmas movies", "All 212 ... from the 1990s"
            lede = (f"All {len(ranked)} Christmas movies from the {heading[:5]}, ranked by Picks Score, "
                    "with where to stream each one in the US.")
    on_tv_link = ' <a href="/hallmark/">What\'s on Hallmark tonight →</a>' if path == vibe_path("hallmark") else ""
    top =", ".join(m["title"] for m in ranked[:3])
    desc = clip(f"{lede.split('.')[0]}. Top picks: {top}.")
    grid = "".join(card(m, "open-list", rank=i) for i, m in enumerate(ranked[:LIST_MAX], 1))
    slug = path.split("/")[2]
    # The home page opens filtered to this list's own vibe or service (a decade has no filter there)
    home = f"/?svc={slug}#browse" if is_svc else f"/?vibe={slug}#browse" if slug in VIBE_LABELS else "/#browse"
    more = (f'<noscript><p class="muted small">Showing the top {LIST_MAX} of {len(ranked)}. '
            f'<a href="{home}">Search and filter all of them →</a></p></noscript>' if len(ranked) > LIST_MAX else "")
    # The compact bar (layout.finder): a /streaming/ page narrows by kind, mood and story; every other list
    # by the services you have and by mood. Only pills that narrow this list are offered (prune). app.js reads /movies.json (shared with the home page, so usually cached)
    # plus this page's order.json, which keeps the page's own ranking.
    bar = finder(ranked, placeholder=f"Search these {len(ranked):,} movies", quick=False, sorts=LIST_SORTS, cls="listbar", prune=True,
                 panels=("type", "mood", "story") if is_svc else ("svc", "mood"))
    grid_attrs = (f'data-src="/movies.json" data-order="{path}order.json" data-total="{len(ranked)}" '
                  f'data-svc-labels="{e(json.dumps(SERVICE_LABELS))}"')
    body = f"""<main>
<section class="hero wrap t-{list_toy(path)}">
  <h1>{e(h1)}</h1>
  <p>{lede}{on_tv_link}</p>
</section>
{bar}
<section class="wrap results" aria-label="Movies">
  <h2 class="vh">The movies</h2>
  <div class="countrow"><p class="count" id="count" aria-live="polite">{len(ranked):,} movies</p></div>
  <div class="grid" id="grid" {grid_attrs}>{grid}</div>{more}
</section>
{links}
</main>"""
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": h1, "item": f"{BASE_URL}{path}"}]}
    full = f"{title} · North Pole Picks"
    return page(full if len(full) <= TITLE_MAX else title, desc, path, body, jsonld=[item_list(ranked, h1), crumbs],
                scripts=f'<script src="{asset("search.js")}" defer></script><script src="{asset("app.js")}" defer></script>',
                head=LIST_NOSCRIPT_CSS)


def list_order(ranked: list[dict]) -> str:
    """/<list>/order.json: the list's movie ids, best first. app.js keeps this order for "Ranked"."""
    return json.dumps([m["id"] for m in ranked], separators=(",", ":"))
