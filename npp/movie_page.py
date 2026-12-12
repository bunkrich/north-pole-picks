"""One page per movie (/movie/<slug>/): where to watch, scores, similar movies, drinking game, facts and TV airings."""
from __future__ import annotations

from datetime import date

from . import research, seasons
from . import score as score_mod
from . import tags as tags_mod
from .layout import (
    BASE_URL, FEW_RATINGS_LABEL, IMG, LEAVING_CREDIT, PUBLIC_RATINGS, RATING_LABELS, SERVICE_LABELS, UNSCORED_LABEL, VIBE_LABELS,
    VOTE_SOURCES, advisory_line, card, card_rating, clip, e, group_plans, imdb_on, meta_line, movie_title,
    other_service, page, poster, public_ratings, rating_text, services, short_date, streams, theater_row, thin,
    vibe_path, with_year,
)
from .list_pages import LIST_VIBES, SHELF_PATHS
from .icons import icon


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
    return (f'<section class="wrap game" id="drinking-game"><h2>{icon("mug")}Drinking game</h2>'
            f'<ul>{items}</ul><p class="muted small">{GAME_NOTE} <a href="/drinking-games/">More drinking games</a></p></section>')


def similar_box(picks: list[dict]) -> str:
    if not picks:
        return ""
    return (f'<section class="wrap alike"><h2>More like this</h2>'
            f'<div class="grid row">{"".join(card(o, "similar") for o in picks)}</div></section>')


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


def rank_box(m: dict, ranks: list[tuple[str, str, int, int]] | None) -> str:
    """Where this movie stands on each best-of list page it appears on, with links (our own data, our own words)."""
    if not ranks:
        return ""
    items = "".join(f'<li><b>#{n:,}</b> of {t:,} · ' + (f'<a href="{e(path)}">{e(label)}</a>' if path else e(label)) + '</li>'
                    for path, label, n, t in ranks)
    return f'<section class="wrap ranks"><h2>Where {e(m["title"])} ranks</h2><ul class="rk">{items}</ul></section>'


def report_link(m: dict, topic: str) -> str:
    """Link to the About page's contact form with this movie and topic filled in (by a tiny script; with
    JavaScript off the form still works and the reader types the title)."""
    from urllib.parse import urlencode
    movie = f'{m["title"]} ({m["year"]}) {BASE_URL}/movie/{m["id"]}/' if m.get("year") else f'{m["title"]} {BASE_URL}/movie/{m["id"]}/'
    return e("/about/?" + urlencode({"topic": topic, "movie": movie}) + "#contact")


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
            f'<a href="{report_link(m, "wrong-info")}">Tell us</a>.</p></details></section>')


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
    return (f"{verb}{when} on {h['where']}" + (f" ({h['country']})" if h.get("country") else "")).rstrip(".") + "."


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
        '<a href="/how-we-score/">How we score</a></p>'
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
    votes = (r.get("tmdb") or {}).get("votes") or 0
    fewbox = (f'<div class="scorebox"><h2>Picks Score</h2><p class="muted noscore"><span class="badge">{FEW_RATINGS_LABEL}</span> '
              f'Only {votes:,} {"person has" if votes == 1 else "people have"} rated it on TMDB so far. We show a Picks Score '
              f'once {score_mod.SHOW_MIN_VOTES} have. <a href="/how-we-score/">How it works</a></p></div>')
    scorebox = (noscore if s.get("picks") is None else fewbox if seasons.few_ratings(m) else
                f'<div class="scorebox"><h2>Picks Score <b class="pnum">{s["picks"]}</b></h2>'
                f'<ul class="sub">{sub}</ul>'
                f'<p class="muted conf">{e((s.get("confidence") or "low").title())} confidence · <a href="/how-we-score/">how it works</a></p></div>')
    # Hallmark / Lifetime / GAF: their Picks Scores are nearly all alike, so say where it stands on its own shelf
    shelf = next(((path, n, t) for path, _label, n, t in (ranks or []) if path in SHELF_PATHS), None)
    shelf_line = (f'<p class="shelf"><b>#{shelf[1]:,}</b> of {shelf[2]:,} {e(VIBE_LABELS[shelf[0].split("/")[2]])} movies, '
                  f'compared with each other · <a href="{e(shelf[0])}">see the list</a></p>' if shelf else "")
    only = ('<p class="muted aonly"><span class="badge">Audience-only</span> No critics score yet, so this one is '
            'based on audience ratings alone.</p>' if s.get("audience_only") and not seasons.few_ratings(m) else "")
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
    watch += (f'<p class="muted small">Listing wrong? <a href="{report_link(m, "where-to-watch")}" '
              f'data-track="report" data-movie="{e(m["id"])}">Report it</a>.</p>')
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
    # The top of the page is a knit panel like every other page's: the backdrop still fades into the red knit,
    # and the poster, title, score and buttons sit on the sweater (Brent, Dec 12, 2026)
    body = f"""<main class="movie">
<section class="hero mvhero">
<div class="backdrop"{backdrop}></div>
<article class="wrap mv">
  <div class="mv-art">{poster(m["poster"], m["title"], "hero", m.get("year"), m["id"])}</div>
  <div class="mv-head">
    <h1>{e(m["title"])}</h1>
    <p class="meta">{e(meta_line(m))}{" · " + e(", ".join(m["genres"][:3])) if m["genres"] else ""}</p>
    {f'<p class="tagline">{e(m["tagline"])}</p>' if m.get("tagline") else ""}
    {f'<p class="premiere"><a href="/new/">🆕</a> {e(prem)}{"<br>" + e(then) if (then := seasons.then_sentence(m)) else ""}</p>' if not m.get("home_premiere") and (prem := seasons.premiere_sentence(m, today or seasons.today_us())) else ""}
  </div>
  <div class="mv-score">{ratebox}</div>
  <div class="mv-body">
    <div class="acts"><a class="btn" href="#watch" data-track="watch-jump" data-movie="{e(m["id"])}">{e(watch_cta(m, today or seasons.today_us()))}</a>{trailer}{'<a class="btn ghost" href="#drinking-game">🍻 Drinking game</a>' if game else ""}</div>
    <p class="overview">{e(m["overview"])}</p>
    {f'<p class="muted">{e(" · ".join(x for x in (("Directed by " + m["director"]) if m.get("director") else "", tags_mod.RELEASE_LABELS.get(m.get("release") or "", "")) if x))}</p>' if m.get("director") or m.get("release") else ""}
    {f'<p class="muted">Starring {e(", ".join(m["cast"][:4]))}</p>' if m.get("cast") else ""}
    {f'<p class="muted">{e(home)}</p>' if (home := home_premiere_sentence(m)) else ""}
    {f'<p class="muted">{e(advisory_line(m))}</p>' if m.get("advisories") else ""}
    <div class="tags">{tags}</div>
  </div>
</article>
</section>
<section class="wrap two">
  <div id="watch"><h2>Where to watch {e(m["title"])}</h2>{watch}</div>
  <div class="picks-col">{shelf_line}{scorebox}{only}{note}</div>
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
          "actor": [{"@type": "Person", "name": n} for n in m["cast"][:5]] if m.get("cast") else None,
          "sameAs": f"https://www.imdb.com/title/{m['imdb_id']}/" if m.get("imdb_id") else None}
    crumbs = {"@context": "https://schema.org", "@type": "BreadcrumbList", "itemListElement": [
        {"@type": "ListItem", "position": 1, "name": "North Pole Picks", "item": f"{BASE_URL}/"},
        {"@type": "ListItem", "position": 2, "name": m["title"], "item": f"{BASE_URL}/movie/{m['id']}/"}]}
    # No aggregateRating: the Picks Score isn't ratings collected on this site, and the vote count
    # would have republished IMDb's numbers in structured data.
    return page(movie_title(m), desc, f"/movie/{m['id']}/", body, noindex=thin(m, today),
                image=f"{IMG}/w780{m['backdrop']}" if m.get("backdrop") else None, og_type="video.movie",
                jsonld=[{k: v for k, v in ld.items() if v is not None}, crumbs],
                # the backdrop is a CSS background, so the browser finds it late; it is the page's largest paint
                head=(f'<link rel="preload" as="image" href="{IMG}/w1280{e(m["backdrop"])}" fetchpriority="high">'
                      if m.get("backdrop") else ""))
