"""Static site generator: data/movies.json → dist/.

No framework and no network. Every page is plain HTML that works without JavaScript
(good for speed and search engines); site/app.js layers search and filters on top.

    dist/index.html                 the browse page, server-rendered
    dist/movie/<slug>/index.html    one page per movie ("is elf on netflix" searches land here)
    dist/movies.json                compact data for the client-side filters
    dist/sitemap.xml, robots.txt, 404.html, assets
"""
from __future__ import annotations

import json
import shutil
from datetime import date
from html import escape
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
SRC = ROOT / "site"
DIST = ROOT / "dist"
SETTINGS = json.loads((ROOT / "site.json").read_text())
BASE_URL = SETTINGS["base_url"]
IMG = "https://image.tmdb.org/t/p"

VIBE_LABELS = {
    "classic": "Classics", "comedy": "Comedy", "romance": "Romance", "family": "Family",
    "animated": "Animated", "hallmark": "Hallmark", "lifetime": "Lifetime", "netflix-original": "Netflix originals",
    "musical": "Musicals", "drama": "Drama", "action": "Action", "horror": "Horror", "magic": "Fantasy",
}

e = lambda s: escape(str(s), quote=True) if s is not None else ""


# -- small view helpers -------------------------------------------------------------------------
def runtime(mins: int | None) -> str:
    if not mins:
        return ""
    h, m = divmod(mins, 60)
    return f"{h}h {m}m" if h and m else f"{h}h" if h else f"{m}m"


def poster(path: str | None, title: str, size: str = "card") -> str:
    if not path:
        return f'<div class="poster ph" role="img" aria-label="{e(title)}"><span>{e(title)}</span></div>'
    sizes = "(max-width:600px) 45vw, 200px" if size == "card" else "(max-width:600px) 40vw, 300px"
    loading = 'loading="lazy" decoding="async"' if size == "card" else 'fetchpriority="high"'
    return (f'<img class="poster" src="{IMG}/w342{e(path)}" srcset="{IMG}/w185{e(path)} 185w, {IMG}/w342{e(path)} 342w, '
            f'{IMG}/w500{e(path)} 500w" sizes="{sizes}" width="342" height="513" alt="{e(title)} poster" {loading}>')


def score_badge(s: dict | None, cls: str = "") -> str:
    if not s or s.get("picks") is None:
        return ""
    tier = "hi" if s["picks"] >= 75 else "mid" if s["picks"] >= 60 else "lo"
    return f'<span class="score {tier} {cls}" title="Picks Score">{s["picks"]}</span>'


def meta_line(m: dict) -> str:
    return " · ".join(x for x in (str(m["year"] or ""), runtime(m["runtime"]), m.get("certification") or "") if x)


def streams(m: dict) -> list[dict]:
    p = m.get("providers", {})
    return p.get("flatrate", []) + p.get("free", []) + p.get("ads", [])


def page(title: str, desc: str, path: str, body: str, *, image: str | None = None, jsonld: dict | None = None,
         scripts: str = "") -> str:
    og = f'<meta property="og:image" content="{e(image)}">' if image else ""
    ld = f'<script type="application/ld+json">{json.dumps(jsonld, ensure_ascii=False)}</script>' if jsonld else ""
    return f"""<!doctype html>
<html lang="en">
<head>
<meta charset="utf-8">
<meta name="viewport" content="width=device-width, initial-scale=1, viewport-fit=cover">
<title>{e(title)}</title>
<meta name="description" content="{e(desc)}">
<link rel="canonical" href="{BASE_URL}{path}">
<meta property="og:title" content="{e(title)}"><meta property="og:description" content="{e(desc)}">
<meta property="og:url" content="{BASE_URL}{path}"><meta property="og:type" content="website">{og}
<meta name="theme-color" content="#0e1116" media="(prefers-color-scheme: dark)">
<meta name="theme-color" content="#ffffff" media="(prefers-color-scheme: light)">
<link rel="icon" href="/icon.svg" type="image/svg+xml">
<link rel="preconnect" href="https://image.tmdb.org">
<link rel="stylesheet" href="/style.css">
{ld}
</head>
<body>
<header class="top"><div class="wrap">
  <a class="brand" href="/">North Pole <b>Picks</b></a>
  <nav><a href="/#browse">Browse</a><a href="/about/">How we score</a></nav>
</div></header>
{body}
<footer class="foot"><div class="wrap">
  <p>North Pole Picks is a free guide to Christmas movies. No cookies, no ads.</p>
  <p class="credits">Movie data and images from <a href="https://www.themoviedb.org">TMDB</a>. Streaming availability from
  <a href="https://www.justwatch.com">JustWatch</a>. Ratings via <a href="https://www.omdbapi.com">OMDb</a>.
  This product uses the TMDB API but is not endorsed or certified by TMDB.</p>
</div></footer>
<script>window.NPP_ANALYTICS={json.dumps(SETTINGS["analytics"])}</script>
<script src="/track.js" defer></script>
{scripts}
</body>
</html>
"""


# -- pages --------------------------------------------------------------------------------------
def card(m: dict) -> str:
    sv = streams(m)
    on = f'<span class="on">{e(sv[0]["name"])}{" +" + str(len(sv) - 1) if len(sv) > 1 else ""}</span>' if sv else ""
    return (f'<a class="card" href="/movie/{e(m["id"])}/" data-id="{e(m["id"])}" data-track="open-movie" data-movie="{e(m["id"])}">'
            f'<div class="art">{poster(m["poster"], m["title"])}{score_badge(m.get("score"))}</div>'
            f'<h3>{e(m["title"])}</h3><p class="meta">{e(meta_line(m))}</p>{on}</a>')


def index_page(movies: list[dict], updated: str) -> str:
    main = [m for m in movies if not m.get("secretly")]
    secret = [m for m in movies if m.get("secretly")]
    vibes = sorted({v for m in movies for v in m["vibes"] if v in VIBE_LABELS}, key=list(VIBE_LABELS).index)
    services = sorted({p["name"] for m in movies for p in streams(m)})
    pills = '<button class="pill" aria-pressed="true" data-vibe="">All</button>' + "".join(
        f'<button class="pill" aria-pressed="false" data-vibe="{v}">{VIBE_LABELS[v]}</button>' for v in vibes)
    opts = "".join(f'<option value="{e(s)}">{e(s)}</option>' for s in services)
    body = f"""<main>
<section class="hero wrap">
  <h1>Every Christmas movie, ranked.</h1>
  <p>One score from critics and audiences, and where to stream it tonight. {len(main)} movies, updated {e(updated)}.</p>
</section>
<section id="browse" class="wrap">
  <div class="tools">
    <input id="q" type="search" placeholder="Search {len(movies)} movies" aria-label="Search movies" autocomplete="off">
    <select id="svc" aria-label="Streaming service"><option value="">Any service</option>{opts}</select>
    <select id="sort" aria-label="Sort"><option value="picks">Top rated</option><option value="popular">Most popular</option>
      <option value="new">Newest</option><option value="old">Oldest</option><option value="az">A–Z</option></select>
  </div>
  <div class="pills" role="group" aria-label="Filter by vibe">{pills}</div>
  <p class="count" id="count" aria-live="polite">{len(main)} movies</p>
  <div class="grid" id="grid">{"".join(card(m) for m in main)}</div>
</section>
<section id="secretly" class="wrap secretly">
  <h2>🎁 Secretly Christmas</h2>
  <p class="muted">Great movies that happen at Christmas but aren't really about it. Yes, Die Hard is here. Argue amongst yourselves.</p>
  <div class="grid" id="grid-secretly">{"".join(card(m) for m in secret)}</div>
</section>
</main>"""
    return page("Best Christmas Movies Ranked, Plus Where to Stream · North Pole Picks",
                "Every Christmas movie with one score from critics and audiences, and where to stream it.",
                "/", body, scripts='<script src="/app.js" defer></script>')


def provider_row(label: str, items: list[dict]) -> str:
    if not items:
        return ""
    chips = "".join(f'<li><img src="{IMG}/w92{e(p["logo"])}" width="36" height="36" alt="" loading="lazy">{e(p["name"])}</li>'
                    for p in items if p.get("logo"))
    return f'<div class="prow"><h3>{label}</h3><ul>{chips}</ul></div>'


def movie_page(m: dict) -> str:
    s, r, p = m.get("score") or {}, m.get("ratings", {}), m.get("providers", {})
    src = []
    if "rt" in r: src.append(("Rotten Tomatoes", f'{r["rt"]["value"]}%'))
    if "metacritic" in r: src.append(("Metacritic", f'{r["metacritic"]["value"]}'))
    if "imdb" in r: src.append(("IMDb", f'{r["imdb"]["value"]:.1f}<small> · {r["imdb"]["votes"]:,} votes</small>'))
    if "tmdb" in r: src.append(("TMDB", f'{r["tmdb"]["value"]:.1f}<small> · {r["tmdb"]["votes"]:,} votes</small>'))
    srcs = "".join(f"<li><span>{n}</span><b>{v}</b></li>" for n, v in src)
    sub = "".join(f'<li><span>{n}</span><b>{s[k]}</b></li>' for n, k in (("Critics", "critics"), ("Audience", "audience"))
                  if s.get(k) is not None)
    watch = (provider_row("Stream", p.get("flatrate", [])) + provider_row("Free", p.get("free", []) + p.get("ads", []))
             + provider_row("Rent", p.get("rent", [])) + provider_row("Buy", p.get("buy", [])))
    watch = watch or '<p class="muted">Not streaming in the US right now.</p>'
    if p.get("link"):
        watch += (f'<p class="muted"><a href="{e(p["link"])}" rel="noopener" data-track="where-to-watch" '
                  f'data-movie="{e(m["id"])}">See all options on JustWatch</a></p>')
    trailer = (f'<a class="btn" href="https://www.youtube.com/watch?v={e(m["trailer"])}" rel="noopener" '
               f'data-track="trailer" data-movie="{e(m["id"])}">▶ Watch trailer</a>'
               if m.get("trailer") else "")
    backdrop = f' style="--bd:url({IMG}/w1280{e(m["backdrop"])})"' if m.get("backdrop") else ""
    tags = "".join(f'<a class="tag" href="/#{v}">{VIBE_LABELS[v]}</a>' for v in m["vibes"] if v in VIBE_LABELS)
    if m.get("secretly"):
        tags = '<a class="tag" href="/#secretly">🎁 Secretly Christmas</a>' + tags
    sv = streams(m)
    where = f"Stream it on {', '.join(x['name'] for x in sv[:3])}." if sv else ""
    desc = f"{m['title']} ({m['year']}): Picks Score {s.get('picks', '–')}. {where} {m['overview'][:120]}".strip()
    body = f"""<main class="movie">
<div class="backdrop"{backdrop}></div>
<article class="wrap mv">
  <div class="mv-art">{poster(m["poster"], m["title"], "hero")}</div>
  <div class="mv-info">
    <h1>{e(m["title"])}</h1>
    <p class="meta">{e(meta_line(m))}{" · " + e(", ".join(m["genres"][:3])) if m["genres"] else ""}</p>
    {f'<p class="tagline">{e(m["tagline"])}</p>' if m.get("tagline") else ""}
    <div class="scorebox">{score_badge(s, "big")}<div><h2>Picks Score</h2><ul class="sub">{sub}</ul>
      <p class="muted conf">{e((s.get("confidence") or "low").title())} confidence · <a href="/about/">how it works</a></p></div></div>
    <p class="overview">{e(m["overview"])}</p>
    {f'<p class="muted">Directed by {e(m["director"])}</p>' if m.get("director") else ""}
    <div class="tags">{tags}</div>
    {trailer}
  </div>
</article>
<section class="wrap two">
  <div><h2>Where to watch</h2>{watch}</div>
  <div><h2>Ratings</h2><ul class="srcs">{srcs}</ul></div>
</section>
</main>"""
    ld = {"@context": "https://schema.org", "@type": "Movie", "name": m["title"], "datePublished": m.get("release_date"),
          "description": m["overview"], "image": f"{IMG}/w500{m['poster']}" if m.get("poster") else None,
          "url": f"{BASE_URL}/movie/{m['id']}/"}
    if s.get("picks") is not None:
        ld["aggregateRating"] = {"@type": "AggregateRating", "ratingValue": s["picks"], "bestRating": 100, "worstRating": 0,
                                 "ratingCount": r.get("imdb", {}).get("votes") or r.get("tmdb", {}).get("votes") or 1}
    return page(f"{m['title']} ({m['year']}): Rating & Where to Watch · North Pole Picks", desc, f"/movie/{m['id']}/", body,
                image=f"{IMG}/w780{m['backdrop']}" if m.get("backdrop") else None,
                jsonld={k: v for k, v in ld.items() if v is not None})


def about_page() -> str:
    body = """<main class="wrap prose">
<h1>How the Picks Score works</h1>
<p>Every movie gets one number out of 100, built from every rating we can find: Rotten Tomatoes and Metacritic
from critics, IMDb and TMDB from audiences.</p>
<h2>1. Everything on the same scale</h2>
<p>IMDb and TMDB are out of 10, so they're multiplied by 10. Rotten Tomatoes (the share of positive reviews) and
Metacritic are already out of 100.</p>
<h2>2. A few votes don't count for much</h2>
<p>A TV movie with 40 votes averaging 8.9 shouldn't outrank <em>Home Alone</em>. Audience ratings are pulled toward the
average Christmas movie until they have enough votes to stand on their own. It's the same idea IMDb uses for its Top 250:</p>
<pre>adjusted = v/(v+m) × rating + m/(v+m) × average</pre>
<p>where <code>v</code> is the movie's vote count and <code>m</code> is 2,500 for IMDb and 150 for TMDB.</p>
<h2>3. Critics and audiences, blended</h2>
<p>We work out a <b>Critics</b> score (Rotten Tomatoes 55%, Metacritic 45%) and an <b>Audience</b> score (IMDb 65%,
TMDB 35%), then blend them 45/55, because these are movies people watch with their families, not for film class.
If a source is missing, the others share its weight.</p>
<h2>4. Confidence</h2>
<p><b>High</b> means three or more sources and 5,000+ votes. <b>Medium</b> means two sources and 300+ votes.
Everything else is <b>low</b>, so treat it as a rough guide.</p>
<p class="muted">The code is open source: <a href="https://github.com/bunkrich/northpolepicks">github.com/bunkrich/northpolepicks</a>.</p>
</main>"""
    return page("How the Picks Score Works · North Pole Picks",
                "How North Pole Picks combines Rotten Tomatoes, Metacritic, IMDb and TMDB into one score.", "/about/", body)


def not_found_page() -> str:
    return page("Not found · North Pole Picks", "That page isn't on the list.", "/404",
                '<main class="wrap prose"><h1>That one\'s not on the list.</h1><p><a href="/">Browse every Christmas movie →</a></p></main>')


def client_json(movies: list[dict]) -> str:
    """Only what the filters need: about 150 bytes a movie."""
    rows = [{"id": m["id"], "t": m["title"], "y": m["year"], "rt": m["runtime"], "c": m.get("certification"),
             "p": m["poster"], "s": (m.get("score") or {}).get("picks"), "pop": m["popularity"], "v": m["vibes"],
             "w": [x["name"] for x in streams(m)], "x": bool(m.get("secretly"))} for m in movies]
    return json.dumps(rows, separators=(",", ":"), ensure_ascii=False)


def build(records: list[dict], out: Path = DIST, updated: str | None = None) -> int:
    movies = [m for m in records if m.get("featured", True)]
    movies.sort(key=lambda m: ((m.get("score") or {}).get("picks") or -1, m["popularity"]), reverse=True)
    updated = updated or date.today().strftime("%b %-d, %Y")
    if out.exists():
        shutil.rmtree(out)
    shutil.copytree(SRC, out)
    (out / "index.html").write_text(index_page(movies, updated))
    (out / "movies.json").write_text(client_json(movies))
    (out / "about").mkdir(exist_ok=True)
    (out / "about" / "index.html").write_text(about_page())
    (out / "404.html").write_text(not_found_page())
    for m in movies:
        d = out / "movie" / m["id"]
        d.mkdir(parents=True, exist_ok=True)
        (d / "index.html").write_text(movie_page(m))
    urls = [f"{BASE_URL}/", f"{BASE_URL}/about/"] + [f"{BASE_URL}/movie/{m['id']}/" for m in movies]
    (out / "sitemap.xml").write_text('<?xml version="1.0" encoding="UTF-8"?>\n<urlset xmlns="http://www.sitemaps.org/schemas/sitemap/0.9">'
                                     + "".join(f"<url><loc>{u}</loc></url>" for u in urls) + "</urlset>\n")
    return len(movies)
