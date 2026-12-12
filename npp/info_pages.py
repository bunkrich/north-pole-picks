"""Small standalone pages: /about/ (with the contact form), /how-we-score/, /privacy/, /drinking-games/,
/removed/ and the 404 page."""
from __future__ import annotations

import json
from html import escape
from pathlib import Path

from . import leaving, lists
from . import score as score_mod
from .layout import ROOT, card, e, imdb_on, page
from .movie_page import GAME_NOTE


def score_page() -> str:
    listed = lists.load()
    scoring = lists.scoring_lists(listed)
    sources = "".join(f'<li><a href="{e(L["url"])}" rel="nofollow noopener" target="_blank">{e(L["publisher"])}</a>: '
                      f'{e(L["title"])}</li>' for L in sorted(scoring, key=lambda L: L["publisher"].lower()))
    body = """<main>
<section class="hero wrap t-medal"><h1>How the Picks Score works</h1>
<p>Every movie gets one number out of 100 that answers one question: <b>how good is this to watch at Christmas?</b>
Not "is it great cinema", but "will you be glad you put it on". It's built from three parts, plus a bonus.</p></section>
<div class="wrap prose">
<h2>1. Audience (40%)</h2>
<p>{audience_sources}, mapped onto 0–100. A TV movie with 40 votes averaging 8.9 shouldn't outrank <em>Home Alone</em>,
so ratings are pulled toward the average Christmas movie until they have enough votes to stand on their own. It's the
same idea IMDb uses for its Top 250:</p>
<pre tabindex="0">adjusted = v/(v+m) × rating + m/(v+m) × average</pre>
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
<h2>Not enough ratings yet</h2>
<p>With only a handful of votes, the formula pulls a movie toward the catalog average, so the number says more about
the average than about the movie. Until a movie has {min_votes} TMDB votes or a critics score, its page says
<b>Not enough ratings yet</b> instead of showing a number. The score still exists and still orders our lists.</p>
<p class="muted">Movie data and ratings are refreshed every day in December. <a href="/about/">About North Pole Picks</a>.</p>
</div>
</main>"""
    body = (body.replace("{audience_sources}", "IMDb ratings (from IMDb's own dataset) and TMDB ratings" if imdb_on()
                         else "TMDB ratings")
            .replace("{priors}", "2,500 for IMDb and 150 for TMDB" if imdb_on() else "150")
            .replace("{nlists}", str(len(scoring))).replace("{sources}", sources)
            .replace("{min_votes}", str(score_mod.SHOW_MIN_VOTES))
            .replace("{checked}", e(listed.get("checked", "")))
            .replace("{leaving_url}", leaving.CREDIT_URL).replace("{leaving_name}", leaving.CREDIT_NAME))
    return page("How the Picks Score Works · North Pole Picks",
                "How North Pole Picks combines audience ratings, critics, rating popularity and best-of lists into one score.",
                "/how-we-score/", body)


# Contact form topics: (value sent to Discord, label shown). Values stay stable so old messages still read right.
CONTACT_TOPICS = (("missing", "A Christmas movie is missing"),
                  ("wrong-info", "Wrong info or tag on a movie"),
                  ("where-to-watch", "Where-to-watch is wrong"),
                  ("bug", "Something on the site is broken"),
                  ("idea", "An idea or feature request"),
                  ("other", "Something else (press, rights, hello)"))


def contact_form() -> str:
    """A plain Netlify form: works with JavaScript off. Netlify finds it in the built HTML at deploy time
    (data-netlify), keeps the messages in the site's private Forms inbox, filters spam, and the
    submission-created function (netlify/functions) forwards each one to Brent's private Discord."""
    opts = "".join(f'<option value="{v}">{e(label)}</option>' for v, label in CONTACT_TOPICS)
    return f"""<form class="contact" name="contact" method="POST" action="/about/thanks/" data-netlify="true"
 netlify-honeypot="company">
<input type="hidden" name="form-name" value="contact">
<p class="hp" aria-hidden="true"><label>Leave this empty <input name="company" tabindex="-1" autocomplete="off"></label></p>
<label for="cf-topic">What's it about?</label>
<select id="cf-topic" name="topic" required><option value="">Choose one</option>{opts}</select>
<label for="cf-movie">Which movie? <span class="opt">optional</span></label>
<input id="cf-movie" name="movie" maxlength="200" placeholder="Title and year, or paste the movie's page link">
<label for="cf-source">Link that backs it up <span class="opt">optional</span></label>
<input id="cf-source" name="source" type="url" maxlength="500" inputmode="url" placeholder="https://">
<label for="cf-message">Message</label>
<textarea id="cf-message" name="message" required maxlength="3000" rows="5"
 placeholder="What should we add, fix or know?"></textarea>
<label for="cf-email">Your email <span class="opt">optional, only if you'd like a reply</span></label>
<input id="cf-email" name="email" type="email" maxlength="200" autocomplete="email" placeholder="you@example.com">
<input type="hidden" name="page" value="">
<p class="muted small">Messages go to Brent's private inbox. We check every report before changing anything, so a fix
can take a day or two. See <a href="/privacy/">Privacy</a>.</p>
<button class="btn" type="submit">Send</button>
</form>
<script>(function(){{var q=new URLSearchParams(location.search),f=document.forms.contact;if(!f)return;
var m=q.get("movie"),t=q.get("topic");if(m)f.movie.value=m.slice(0,200);
if(t&&f.topic.querySelector('option[value="'+t.replace(/[^a-z-]/g,"")+'"]'))f.topic.value=t;
f.page.value=(document.referrer||"").slice(0,300);}})();</script>"""


def about_page() -> str:
    body = f"""<main class="wrap prose">
<h1>About North Pole Picks</h1>
<p><b>North Pole Picks is a free guide to Christmas movies.</b> Every Christmas movie we can find, one score that
answers "will I be glad I put this on?", and where to watch it in the US tonight. It's for anyone standing in front of
five streaming apps on a December night trying to pick something.</p>
<p>No ads, no cookies, no accounts, no affiliate links. It's an independent site, not affiliated with any studio,
network or streaming service.</p>

<h2>Where the info comes from</h2>
<ul>
<li><b>Movies, posters and ratings:</b> <a href="https://www.themoviedb.org">TMDB</a>, plus critics scores via
<a href="https://www.wikidata.org">Wikidata</a>.</li>
<li><b>Where to watch:</b> <a href="https://www.justwatch.com">JustWatch</a>, via TMDB.</li>
<li><b>The Picks Score:</b> our own formula. <a href="/how-we-score/">Here's exactly how it works</a>.</li>
</ul>
<p>A script refreshes everything every morning in December and weekly the rest of the year. Each refresh writes an
honest log of what changed, what failed and what needed a human.</p>

<h2>What it gets wrong</h2>
<p>Streaming catalogs change daily and the data behind them can lag, so always check the service before you settle
in. Tags like "Hallmark" or "romance" start from rules and get hand-checked, and with thousands of movies some will
still be off. When you spot one, the form below is the fastest way to get it fixed.</p>

<h2>Who made it</h2>
<p>Created by Brent Unkrich, an independent product builder in New York. More of his work is at
<a href="https://bunkrich.com">bunkrich.com</a> and on TikTok at
<a href="https://www.tiktok.com/@bunkrich" rel="noopener">@bunkrich</a>.</p>
<p>It's a static site written in Python, built and hosted on Netlify, with the data refresh running on GitHub
Actions. It was designed and developed with AI-assisted tools, mainly Claude, with human-led product decisions,
testing and ongoing maintenance. Tag reviews have also used ChatGPT and Gemini as second opinions, and every proposed
change is checked and logged before it goes live. The daily refresh itself is plain scripts: no AI writes the scores
or the watch listings.</p>

<h2 id="contact">Tell us something</h2>
<p>Missing movie, wrong streaming info, a bug or an idea: send it here.</p>
{contact_form()}
</main>"""
    return page("About North Pole Picks · Free Christmas Movie Guide",
                "North Pole Picks is a free, ad-free guide to every Christmas movie: one score and where to watch it in "
                "the US. Who made it, where the data comes from, and how to report a problem.",
                "/about/", body)


def thanks_page() -> str:
    return page("Thanks · North Pole Picks", "Your message was sent.", "/about/thanks/", noindex=True, body=
                '<main class="wrap prose"><h1>Got it, thank you!</h1><p>Your message is in. Every report gets '
                'checked before anything on the site changes, so a fix can take a day or two.</p>'
                '<p><a href="/">Back to the movies →</a></p></main>')


def privacy_page() -> str:
    body = """<main class="wrap prose">
<h1>Privacy</h1>
<p>Short version: no ads, no cookies, no accounts, and we don't sell or share anything.</p>
<h2>Visit counts</h2>
<p>We count visits with <a href="https://umami.is">Umami</a> and
<a href="https://www.cloudflare.com/web-analytics/">Cloudflare Web Analytics</a>. Both are cookie-free and report
anonymous totals (pages viewed, rough country, device type), not who you are. They are outside services, so your
browser does talk to them.</p>
<h2>The contact form</h2>
<p>If you send a message, it's stored by our host, <a href="https://www.netlify.com">Netlify</a>, in the site's
private forms inbox, and a copy is posted to a private Discord channel that only Brent can see. Netlify also checks
messages for spam. Your email is optional and only used to reply to you. To have a message deleted, send another one
asking.</p>
<h2>On your device</h2>
<p>The Matchmaker can remember the streaming services you pick, and the site notes that you've already seen the
gift-wrap opening this visit so it doesn't play again. Both stay in your browser; nothing is sent anywhere.</p>
<h2>Links out</h2>
<p>Watch buttons link to streaming services, TMDB and JustWatch. Their own privacy policies apply once you're there.</p>
<p class="muted">Last updated December 10, 2026. <a href="/about/">About North Pole Picks</a>.</p>
</main>"""
    return page("Privacy · North Pole Picks", "North Pole Picks has no ads, no cookies and no accounts. What the visit "
                "counter and the contact form do with your information.", "/privacy/", body)


def games_page(movies: list[dict]) -> str:
    grid = "".join(card(m, "open-game") for m in movies)
    body = f"""<main>
<section class="hero wrap t-popcorn"><h1>Christmas movie drinking games</h1>
<p>A simple set of rules for {len(movies)} Christmas favorites. Pick a movie, pour something festive, and play along.
{GAME_NOTE}</p></section>
<section class="wrap results"><h2 class="vh">The games</h2>
<div class="grid">{grid}</div></section>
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
