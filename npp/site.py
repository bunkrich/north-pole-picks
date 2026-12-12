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

import json
import shutil
from datetime import date, datetime, timezone
from pathlib import Path

from . import airings, changes, leaving, research, seasons
from .similar import similar

# Page modules. Everything is also re-exported here, so `site.card`, `site.movie_page` etc. keep working for
# npp/quiz.py, npp/ontv.py, the tests and tools; new code should import from the module that owns the name.
from .layout import (  # noqa: F401
    BASE_URL, CARD_MIN_VOTES, CHANNELS, DIST, ET, IMG, LEAVING_CREDIT, LIVE_TV, NAV, NOSCRIPT_CSS, ORIGIN_TAGS,
    PAID_IN_ADS, PLACEHOLDER_STYLES, PLANS, PUBLIC_RATINGS, QUICK_PICKS, RATING_LABELS, ROOT, SERVICES,
    SERVICE_LABELS, SETTINGS, SLIDERS_ICON, SRC, TITLE_MAX, TOP_PICK_SHARE, UNSCORED_LABEL, VIBE_LABELS, VIBE_ROWS,
    VOTE_SOURCES, _picks, advisory_line, asset, card, card_rating, clip, decade_path, e, group_plans, hot,
    imdb_credit, imdb_on, is_free, item_list, ld_json, mark_tiers, meta_line, movie_title, nav, next_on_tv,
    other_service, page, placeholder, plan_parts, poster, public_ratings, rating_text, release_card, rent_or_buy,
    runtime, service_key, service_path, services, short_date, streams, theater_row, thin, vibe_path, with_year,
)
from .list_pages import (  # noqa: F401
    DECADES, KEEP_CASE, LIST_MAX, LIST_MIN, LIST_VIBES, VIBE_TITLES, browse_links, list_order, list_page, list_targets,
)
from .new_pages import (  # noqa: F401
    HOW_FILTERS, how_filter, leaving_section, moves_section, new_page, season_nav, season_page,
)
from .home import (  # noqa: F401
    SSR_CARDS, STRIP_SOON, index_page, new_strip,
)
from .movie_page import (  # noqa: F401
    CONN, GAME_NOTE, GAME_VERBS, _clock, _host, _money, _src, change_notes, critics_outlets, game_box,
    home_premiere_sentence, movie_page, provider_row, rank_box, research_box, similar_box, watch_cta,
)
from .places import (  # noqa: F401
    place_page, places_index_page,
)
from .info_pages import (  # noqa: F401
    about_page, games_page, load_games, not_found_page, privacy_page, removed_page, score_page,
    thanks_page,
)
from .az import (  # noqa: F401
    ARTICLES, AZ_LABEL, CURRENT, az_groups, az_index_page, az_key, az_nav, az_page, az_row, sort_title,
)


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
        if m.get("cast"):
            row["ca"] = ", ".join(m["cast"][:4])   # search by actor (site/search.js); never shown on cards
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
    # CSS and JS are cached for a year (netlify.toml), so every page must ask for the hashed URL. The hand-written
    # /me page is the one static page that links the stylesheet, so it gets the hash here.
    me = out / "me" / "index.html"
    me.write_text(me.read_text().replace('href="/style.css"', f'href="{asset("style.css")}"'))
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
    for sub, html in (("about/thanks", thanks_page()), ("how-we-score", score_page()), ("privacy", privacy_page())):
        (out / sub).mkdir(parents=True, exist_ok=True)
        (out / sub / "index.html").write_text(html)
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
        (d / "order.json").write_text(list_order(ranked))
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
    holiday_urls = holiday_pages(movies, by_id, out, updated, today, places, tv_checked)
    urls = ([f"{BASE_URL}/", f"{BASE_URL}/match/", f"{BASE_URL}/on-tv/", f"{BASE_URL}/hallmark/", f"{BASE_URL}/new/", f"{BASE_URL}/about/", f"{BASE_URL}/how-we-score/", f"{BASE_URL}/privacy/", f"{BASE_URL}/drinking-games/"]
            + [f"{BASE_URL}/new/{y}/" for y in archive] + [f"{BASE_URL}{p}" for p, _, _ in targets]
            + [f"{BASE_URL}/movies/"] + [f"{BASE_URL}/movies/{k}/" for k in groups]
            + ([f"{BASE_URL}/set-in/"] + [f"{BASE_URL}/set-in/{s}/" for s, _, _ in summary] if summary else [])
            + [f"{BASE_URL}/movie/{m['id']}/" for m in movies if not thin(m, today)] + holiday_urls)
    stamp = today.isoformat()   # every page is rebuilt from the daily data refresh
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                     + "".join(f"<url><loc>{u}</loc><lastmod>{stamp}</lastmod></url>" for u in urls) + "</urlset>\n")
    return len(movies)


def holiday_pages(movies: list[dict], by_id: dict[str, dict], out: Path, updated: str, today: date,
                  places: dict[str, str], tv_checked: str) -> list[str]:
    """/thanksgiving/ and /hanukkah/ (npp/holidays.py): a browse page with search and filters, its own movies.json,
    and a movie page for each movie that isn't a Christmas movie. Returns the URLs for the sitemap."""
    from . import holidays, pipeline
    from .home import browse_page
    from .layout import hot_scale, hot_value
    cur, stored, scale = pipeline.load_curation(), holidays.load(), hot_scale(movies)
    sections: dict[str, list[dict]] = {}
    for key in holidays.HOLIDAYS:
        ms = holidays.section(key, stored.get(key, []), movies, cur)
        for m in ms:
            if not m.get("holiday_only"):
                continue
            if m["id"] in by_id and by_id[m["id"]]["tmdb_id"] != m["tmdb_id"]:
                m["id"] = f"{m['id']}-{m['tmdb_id']}"   # same title and year as a Christmas movie
            m.update(hot=hot_value(m, scale), top_pick=False, is_new=seasons.is_new(m, today), on_tv=None)
        if ms:
            sections[key] = ms
    urls: list[str] = []
    for key, ms in sections.items():
        h = holidays.HOLIDAYS[key]
        others = " · ".join(['<a href="/">🎄 Christmas movies</a>'] + [
            f'<a href="{o.path}">{o.emoji} {o.label} movies</a>' for k, o in holidays.HOLIDAYS.items()
            if k != key and k in sections])
        hero = (f"<h1>{h.emoji} {h.label} movies</h1>\n  <p>{len(ms):,} {h.label} movies and where to stream each one in the US. "
                f"{e(h.blurb)} Updated {e(updated)}.</p>\n  <p class=\"muted small\">{others}</p>")
        footer = f'<section class="wrap lists"><h2>More holidays</h2><p>{others}</p></section>'
        d = out / key
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(browse_page(
            ms, path=h.path, hero=hero, hero_cls=f"h-{key}", footer=footer, data_src=f"{h.path}movies.json", noun=f"{h.label} movies",
            title=f"{h.label} Movies: Where to Stream Every One · North Pole Picks",
            desc=f"All {len(ms)} {h.label} movies with where to stream each one in the US. Search and filter by service, mood and more.",
            list_name=f"{h.label} movies"))
        (d / "movies.json").write_text(client_json(ms, load_aliases()))
        urls.append(f"{BASE_URL}{h.path}")
        ranked = sorted((m for m in ms if (m.get("score") or {}).get("picks") is not None),
                        key=lambda m: m["score"]["picks"], reverse=True)
        rank = {m["tmdb_id"]: (h.path, f"{h.label} movies", i, len(ranked)) for i, m in enumerate(ranked, 1)}
        local = {m["id"]: m for m in ms}
        alike = similar(ms)
        for m in ms:
            if not m.get("holiday_only"):
                continue
            md = out / "movie" / m["id"]
            md.mkdir(parents=True, exist_ok=True)
            (md / "index.html").write_text(movie_page(
                m, updated, [local[i] for i in alike.get(m["id"], []) if i in local], None, today, None,
                [rank[m["tmdb_id"]]] if m["tmdb_id"] in rank else None, None, places, tv_checked))
            if not thin(m, today):
                urls.append(f"{BASE_URL}/movie/{m['id']}/")
    return urls

