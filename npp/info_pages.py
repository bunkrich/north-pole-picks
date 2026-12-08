"""Small standalone pages: /about/, /drinking-games/, /removed/ and the 404 page."""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

from . import leaving, lists
from .layout import ROOT, card, e, imdb_on, page
from .movie_page import GAME_NOTE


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


def load_games(path: Path = ROOT / "data" / "drinking_games.json") -> dict[str, list]:
    try:
        return json.loads(path.read_text()).get("games", {})
    except FileNotFoundError:   # a typo in the JSON must fail the build, not quietly empty the page
        return {}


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
